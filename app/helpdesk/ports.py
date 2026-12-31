from collections.abc import AsyncGenerator
from datetime import date
from typing import Protocol


class ModelUnavailable(Exception):
    """Nenhum modelo permitido para a capacidade respondeu."""


class LanguageModel(Protocol):
    async def complete(self, capability: str, task: str, content: str) -> str: ...

    def stream(self, capability: str, task: str, content: str) -> AsyncGenerator[str, None]: ...


class TicketSource(Protocol):
    def in_period(self, start: date, end: date) -> list[dict]: ...
