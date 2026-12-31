import asyncio
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import date

from fastapi import HTTPException
from pydantic import BaseModel

from .ports import LanguageModel, ModelUnavailable, TicketSource

CAPABILITY = "topics-report"
TICKETS_PER_CALL = 150
CONCURRENT_CALLS = 17
# invariant: menor que os 60 s em que o pedido precisa terminar ou falhar
DEADLINE_SECONDS = 55

logger = logging.getLogger(__name__)


class Topic(BaseModel):
    topic: str
    count: int
    examples: list[str]


class TopicsReport(BaseModel):
    start: date
    end: date
    total_tickets: int
    topics: list[Topic]


@dataclass
class ReportRequest:
    id: str
    state: str = "pending"
    done: int = 0
    total: int = 0
    result: TopicsReport | None = None
    reason: str | None = None
    # hazard: o laço de eventos guarda só uma referência fraca; sem esta, a tarefa pode sumir no meio
    task: asyncio.Task | None = None


class Reports:
    def __init__(self, model: LanguageModel, tickets: TicketSource):
        self._model = model
        self._tickets = tickets
        self._requests: dict[str, ReportRequest] = {}

    def request(self, start: date, end: date) -> ReportRequest:
        if start > end:
            raise HTTPException(status_code=422, detail="A data inicial é posterior à data final")
        request = ReportRequest(id=uuid.uuid4().hex)
        self._requests[request.id] = request
        request.task = asyncio.create_task(self._run(request, start, end))
        return request

    def find(self, request_id: str) -> ReportRequest | None:
        return self._requests.get(request_id)

    async def _run(self, request: ReportRequest, start: date, end: date) -> None:
        try:
            async with asyncio.timeout(DEADLINE_SECONDS):
                request.result = await self._topics(request, start, end)
            request.state = "done"
        # why: qualquer exceção encerra o pedido; uma que escapasse o deixaria preso em running
        except Exception as error:
            request.reason = reason_for(error)
            request.state = "failed"
            logger.warning("Relatório %s falhou: %s", request.id, request.reason, exc_info=error)

    async def _topics(self, request: ReportRequest, start: date, end: date) -> TopicsReport:
        # why: a leitura do arquivo bloqueia; fora do laço de eventos, as outras features continuam respondendo
        selected = await asyncio.to_thread(self._tickets.in_period, start, end)
        request.total = len(selected)
        request.state = "running"

        slots = asyncio.Semaphore(CONCURRENT_CALLS)

        async def analyze(batch: list[dict]) -> list[dict]:
            content = "\n".join(f"[{t['id']}] {t['text']}" for t in batch)
            async with slots:
                answer = await self._model.complete(CAPABILITY, "topics", content)
            topics = json.loads(answer)["topics"]
            request.done += len(batch)
            return topics

        # O mês inteiro não cabe numa chamada: processa em lotes, vários ao mesmo tempo.
        async with asyncio.TaskGroup() as group:
            tasks = [
                group.create_task(analyze(selected[first:first + TICKETS_PER_CALL]))
                for first in range(0, len(selected), TICKETS_PER_CALL)
            ]
        topics = merge([task.result() for task in tasks])
        return TopicsReport(start=start, end=end, total_tickets=len(selected), topics=topics)


def merge(answers: list[list[dict]]) -> list[Topic]:
    # invariant: na ordem dos tickets, não na de chegada; dela dependem os três exemplos de cada tema
    totals: dict[str, dict] = {}
    for answer in answers:
        for item in answer:
            current = totals.setdefault(item["topic"], {"count": 0, "examples": []})
            current["count"] += item["count"]
            current["examples"] = (current["examples"] + item["examples"])[:3]

    items = [Topic(topic=name, **data) for name, data in totals.items()]
    items.sort(key=lambda t: (-t.count, t.topic))
    return items


def reason_for(error: Exception) -> str:
    if isinstance(error, TimeoutError):
        return "O serviço de IA não respondeu dentro do prazo"
    if isinstance(error, ExceptionGroup) and error.subgroup(ModelUnavailable):
        return "O serviço de IA está indisponível no momento"
    return "O relatório não pôde ser gerado"
