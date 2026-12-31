import asyncio
import json
import re

from fastapi import HTTPException
from pydantic import BaseModel

from .ports import LanguageModel

CAPABILITY = "order-extraction"
# why: o gateway limita cada tentativa, mas não a soma delas; a resposta precisa sair em até 15 s
DEADLINE_SECONDS = 12
ORDER_FORMAT = re.compile(r"^#\d{6}$")


class OrderData(BaseModel):
    ticket_id: str
    order_number: str | None
    product: str | None


async def extract(model: LanguageModel, ticket_id: str, text: str) -> OrderData:
    async with asyncio.timeout(DEADLINE_SECONDS):
        answer = await model.complete(CAPABILITY, "extract", text)
    data = json.loads(answer)
    order_number = data.get("order_number")
    if order_number is not None and not ORDER_FORMAT.match(order_number):
        raise HTTPException(status_code=502, detail="Número de pedido em formato inválido")
    return OrderData(ticket_id=ticket_id, order_number=order_number, product=data.get("product"))
