import logging
import os
from datetime import date

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import classification, extraction, report, suggestion
from .classification import Classification
from .extraction import OrderData
from .gateway import Gateway
from .ports import ModelUnavailable
from .report import TopicsReport
from .tickets import TicketsFile

logger = logging.getLogger(__name__)
app = FastAPI(title="Helpdesk")
model = Gateway(os.environ["GATEWAY_BASE_URL"], os.environ["GATEWAY_API_KEY"])
tickets = TicketsFile("/data/tickets.jsonl")


class TicketInput(BaseModel):
    ticket_id: str = Field(min_length=1)
    text: str = Field(min_length=1)


class PeriodInput(BaseModel):
    start: date
    end: date


@app.exception_handler(ModelUnavailable)
async def model_unavailable(request: Request, error: ModelUnavailable):
    return JSONResponse({"detail": "O serviço de IA está indisponível no momento"}, status_code=503)


@app.exception_handler(TimeoutError)
async def deadline_exceeded(request: Request, error: TimeoutError):
    logger.warning("Prazo vencido: rota=%s", request.url.path)
    return JSONResponse({"detail": "O serviço de IA não respondeu dentro do prazo"}, status_code=503)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tickets/classification")
async def classify_ticket(ticket: TicketInput) -> Classification:
    return await classification.classify(model, ticket.ticket_id, ticket.text)


@app.post("/tickets/reply-suggestion")
async def suggest_reply(ticket: TicketInput) -> StreamingResponse:
    events = await suggestion.suggest(model, ticket.ticket_id, ticket.text)
    # why: sem este cabeçalho a borda acumula os trechos e os entrega de uma vez
    return StreamingResponse(events, media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


@app.post("/tickets/extraction")
async def extract_order_data(ticket: TicketInput) -> OrderData:
    return await extraction.extract(model, ticket.ticket_id, ticket.text)


@app.post("/reports/topics")
async def topics_report(period: PeriodInput) -> TopicsReport:
    return await report.topics(model, tickets, period.start, period.end)
