import asyncio
import json
import logging
from collections.abc import AsyncGenerator

from .ports import LanguageModel, ModelUnavailable

CAPABILITY = "reply-suggestion"
FIRST_CHUNK_SECONDS = 20
# invariant: menor que os 30 s sem dados que a borda tolera; senão ela corta a resposta sem o evento de erro
SILENCE_SECONDS = 20

logger = logging.getLogger(__name__)


async def suggest(model: LanguageModel, ticket_id: str, text: str) -> AsyncGenerator[str, None]:
    chunks = model.stream(CAPABILITY, "suggest", text)
    # why: esperar o primeiro trecho antes de responder permite devolver 503; depois dele o status 200 já foi enviado
    async with asyncio.timeout(FIRST_CHUNK_SECONDS):
        first = await anext(chunks, None)
    if first is None:
        raise ModelUnavailable(CAPABILITY)
    return events(ticket_id, first, chunks)


async def events(ticket_id: str, first: str, chunks: AsyncGenerator[str, None]) -> AsyncGenerator[str, None]:
    try:
        chunk = first
        while chunk is not None:
            yield f"data: {encode({'chunk': chunk})}\n\n"
            async with asyncio.timeout(SILENCE_SECONDS):
                chunk = await anext(chunks, None)
        yield f"event: end\ndata: {encode({'ticket_id': ticket_id})}\n\n"
    except (ModelUnavailable, TimeoutError) as error:
        logger.warning("Sugestão interrompida: tipo=%s", type(error).__name__)
        message = {"ticket_id": ticket_id, "message": "A geração foi interrompida"}
        yield f"event: error\ndata: {encode(message)}\n\n"
    finally:
        await chunks.aclose()


def encode(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)
