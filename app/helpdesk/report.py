import asyncio
import json
from datetime import date

from fastapi import HTTPException
from pydantic import BaseModel

from .ports import LanguageModel, TicketSource

CAPABILITY = "topics-report"
TICKETS_PER_CALL = 150


class Topic(BaseModel):
    topic: str
    count: int
    examples: list[str]


class TopicsReport(BaseModel):
    start: date
    end: date
    total_tickets: int
    topics: list[Topic]


async def topics(model: LanguageModel, tickets: TicketSource, start: date, end: date) -> TopicsReport:
    if start > end:
        raise HTTPException(status_code=422, detail="A data inicial é posterior à data final")

    # why: a leitura do arquivo bloqueia; fora do laço de eventos, as outras features continuam respondendo
    selected = await asyncio.to_thread(tickets.in_period, start, end)

    # O mês inteiro não cabe numa chamada: processa em lotes, um depois do outro.
    totals: dict[str, dict] = {}
    for first in range(0, len(selected), TICKETS_PER_CALL):
        batch = selected[first:first + TICKETS_PER_CALL]
        content = "\n".join(f"[{t['id']}] {t['text']}" for t in batch)
        answer = json.loads(await model.complete(CAPABILITY, "topics", content))
        for item in answer["topics"]:
            current = totals.setdefault(item["topic"], {"count": 0, "examples": []})
            current["count"] += item["count"]
            current["examples"] = (current["examples"] + item["examples"])[:3]

    items = [Topic(topic=name, **data) for name, data in totals.items()]
    items.sort(key=lambda t: (-t.count, t.topic))
    return TopicsReport(start=start, end=end, total_tickets=len(selected), topics=items)
