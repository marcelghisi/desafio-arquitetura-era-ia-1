import json

from fastapi import HTTPException
from pydantic import BaseModel

from .ports import LanguageModel

CAPABILITY = "ticket-classification"
CATEGORIES = {"delivery", "payment", "exchange_return", "product_defect", "other"}
PRIORITIES = {"low", "medium", "high"}


class Classification(BaseModel):
    ticket_id: str
    category: str
    priority: str


def classify(model: LanguageModel, ticket_id: str, text: str) -> Classification:
    data = json.loads(model.complete(CAPABILITY, "classify", text))
    if data.get("category") not in CATEGORIES or data.get("priority") not in PRIORITIES:
        raise HTTPException(status_code=502, detail="Classificação fora dos valores permitidos")
    return Classification(ticket_id=ticket_id, **data)
