from datetime import date

from pydantic import BaseModel, Field


class TicketInput(BaseModel):
    ticket_id: str = Field(min_length=1)
    text: str = Field(min_length=1)


class PeriodInput(BaseModel):
    start: date
    end: date
