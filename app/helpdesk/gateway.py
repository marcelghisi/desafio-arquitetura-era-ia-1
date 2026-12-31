import logging
from collections.abc import AsyncGenerator

from openai import APIError, AsyncOpenAI

from .ports import LanguageModel, ModelUnavailable

logger = logging.getLogger(__name__)


class Gateway(LanguageModel):
    def __init__(self, base_url: str, api_key: str):
        # why: quem repete a chamada é o gateway; repetir aqui também multiplicaria as tentativas
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key, max_retries=0)

    async def complete(self, capability: str, task: str, content: str) -> str:
        try:
            response = await self._client.chat.completions.create(
                model=capability,
                messages=[{"role": "user", "content": f"TASK: {task}\n{content}"}],
            )
        except APIError as error:
            raise unavailable(capability, error) from None
        return response.choices[0].message.content

    async def stream(self, capability: str, task: str, content: str) -> AsyncGenerator[str, None]:
        try:
            chunks = await self._client.chat.completions.create(
                model=capability,
                messages=[{"role": "user", "content": f"TASK: {task}\n{content}"}],
                stream=True,
            )
            # why: fechar a resposta encerra a geração no gateway quando quem lê desiste no meio
            async with chunks:
                async for chunk in chunks:
                    if chunk.choices and chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content
        except APIError as error:
            raise unavailable(capability, error) from None


def unavailable(capability: str, error: APIError) -> ModelUnavailable:
    # hazard: o corpo do erro traz o hash da chave e o motivo da recusa; ele não vai para o log nem para a resposta
    logger.warning(
        "Falha no gateway: capacidade=%s tipo=%s status=%s",
        capability,
        type(error).__name__,
        getattr(error, "status_code", None),
    )
    return ModelUnavailable(capability)
