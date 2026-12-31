import logging
import os
from datetime import date

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import classification, extraction, suggestion
from .classification import Classification
from .extraction import OrderData
from .gateway import Gateway
from .ports import ModelUnavailable
from .report import Reports, TopicsReport
from .tickets import TicketsFile

logger = logging.getLogger(__name__)
app = FastAPI(title="Helpdesk")
model = Gateway(os.environ["GATEWAY_BASE_URL"], os.environ["GATEWAY_API_KEY"])
reports = Reports(model, TicketsFile("/data/tickets.jsonl"))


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


@app.post("/reports/topics", status_code=202, response_class=Response)
async def request_topics_report(period: PeriodInput):
    request = reports.request(period.start, period.end)
    headers = {"Location": f"/reports/topics/status/{request.id}", "Retry-After": "5"}
    return Response(status_code=202, headers=headers)


@app.get("/reports/topics/status/{request_id}")
async def topics_report_status(request_id: str):
    request = reports.find(request_id)
    if request is None:
        raise HTTPException(status_code=404, detail="Relatório não encontrado")
    if request.state == "done":
        return Response(status_code=303, headers={"Location": f"/reports/topics/{request.id}"})
    if request.state == "running":
        return {"state": request.state, "progress": f"{request.done}/{request.total}"}
    if request.state == "failed":
        return {"state": request.state, "reason": request.reason}
    return {"state": request.state}


@app.get("/reports/topics/{request_id}")
async def topics_report(request_id: str) -> TopicsReport:
    request = reports.find(request_id)
    if request is None or request.result is None:
        raise HTTPException(status_code=404, detail="Relatório não encontrado")
    return request.result
