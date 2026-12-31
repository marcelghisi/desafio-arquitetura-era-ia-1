import os
from datetime import date

from fastapi import FastAPI
from pydantic import BaseModel, Field

from . import classification, extraction, report, suggestion
from .classification import Classification
from .extraction import OrderData
from .gateway import Gateway
from .report import TopicsReport
from .suggestion import ReplySuggestion
from .tickets import TicketsFile

app = FastAPI(title="Helpdesk")
model = Gateway(os.environ["GATEWAY_BASE_URL"], os.environ["GATEWAY_API_KEY"])
tickets = TicketsFile("/data/tickets.jsonl")


class TicketInput(BaseModel):
    ticket_id: str = Field(min_length=1)
    text: str = Field(min_length=1)


class PeriodInput(BaseModel):
    start: date
    end: date


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tickets/classification")
def classify_ticket(ticket: TicketInput) -> Classification:
    return classification.classify(model, ticket.ticket_id, ticket.text)


@app.post("/tickets/reply-suggestion")
def suggest_reply(ticket: TicketInput) -> ReplySuggestion:
    return suggestion.suggest(model, ticket.ticket_id, ticket.text)


@app.post("/tickets/extraction")
def extract_order_data(ticket: TicketInput) -> OrderData:
    return extraction.extract(model, ticket.ticket_id, ticket.text)


@app.post("/reports/topics")
def topics_report(period: PeriodInput) -> TopicsReport:
    return report.topics(model, tickets, period.start, period.end)
