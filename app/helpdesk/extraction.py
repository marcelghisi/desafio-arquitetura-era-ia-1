import json
import re

from fastapi import HTTPException
from pydantic import BaseModel

from .ports import LanguageModel

CAPABILITY = "order-extraction"
ORDER_FORMAT = re.compile(r"^#\d{6}$")


class OrderData(BaseModel):
    ticket_id: str
    order_number: str | None
    product: str | None


def extract(model: LanguageModel, ticket_id: str, text: str) -> OrderData:
    data = json.loads(model.complete(CAPABILITY, "extract", text))
    order_number = data.get("order_number")
    if order_number is not None and not ORDER_FORMAT.match(order_number):
        raise HTTPException(status_code=502, detail="Número de pedido em formato inválido")
    return OrderData(ticket_id=ticket_id, order_number=order_number, product=data.get("product"))
