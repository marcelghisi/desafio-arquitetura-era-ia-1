import asyncio
import json

from fastapi import HTTPException
from pydantic import BaseModel

from .ports import LanguageModel

CAPABILITY = "ticket-classification"
# why: o gateway limita cada tentativa, mas não a soma delas; a resposta precisa sair em até 15 s
DEADLINE_SECONDS = 12
CATEGORIES = {"delivery", "payment", "exchange_return", "product_defect", "other"}
PRIORITIES = {"low", "medium", "high"}


class Classification(BaseModel):
    ticket_id: str
    category: str
    priority: str


async def classify(model: LanguageModel, ticket_id: str, text: str) -> Classification:
    async with asyncio.timeout(DEADLINE_SECONDS):
        answer = await model.complete(CAPABILITY, "classify", text)
    data = json.loads(answer)
    if data.get("category") not in CATEGORIES or data.get("priority") not in PRIORITIES:
        raise HTTPException(status_code=502, detail="Classificação fora dos valores permitidos")
    return Classification(ticket_id=ticket_id, **data)
