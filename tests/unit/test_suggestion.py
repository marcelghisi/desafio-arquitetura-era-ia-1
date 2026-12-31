import asyncio
import json
import unittest
from unittest.mock import patch

from helpdesk import suggestion
from helpdesk.ports import ModelUnavailable


class FakeModel:
    """Entrega cada item na ordem: um texto é um trecho, uma exceção é lançada e um número é uma espera."""

    def __init__(self, *items):
        self.items = items
        self.calls = []
        self.closed = False

    async def stream(self, capability: str, task: str, content: str):
        self.calls.append((capability, task, content))
        try:
            for item in self.items:
                if isinstance(item, Exception):
                    raise item
                if isinstance(item, str):
                    yield item
                else:
                    await asyncio.sleep(item)
        finally:
            self.closed = True


async def collect(model) -> list[str]:
    return [event async for event in await suggestion.suggest(model, "TK-1", "Olá")]


ERROR = 'event: error\ndata: {"ticket_id": "TK-1", "message": "A geração foi interrompida"}\n\n'


class SuggestTest(unittest.IsolatedAsyncioTestCase):
    async def test_sends_the_chunks_in_order_and_then_the_end(self):
        model = FakeModel("Olá! ", "Já verifiquei", "\n\ntudo.")

        self.assertEqual(
            await collect(model),
            [
                'data: {"chunk": "Olá! "}\n\n',
                'data: {"chunk": "Já verifiquei"}\n\n',
                "data: " + json.dumps({"chunk": "\n\ntudo."}) + "\n\n",
                'event: end\ndata: {"ticket_id": "TK-1"}\n\n',
            ],
        )
        self.assertEqual(model.calls, [("reply-suggestion", "suggest", "Olá")])
        self.assertTrue(model.closed)

    async def test_fails_before_responding_when_no_chunk_arrives(self):
        for name, model in {
            "falha": FakeModel(ModelUnavailable("reply-suggestion")),
            "geração vazia": FakeModel(),
        }.items():
            with self.subTest(name), self.assertRaises(ModelUnavailable):
                await suggestion.suggest(model, "TK-1", "Olá")

    async def test_gives_up_when_the_first_chunk_takes_too_long(self):
        model = FakeModel(5, "tarde demais")

        with patch.object(suggestion, "FIRST_CHUNK_SECONDS", 0.01), self.assertRaises(TimeoutError):
            await suggestion.suggest(model, "TK-1", "Olá")

        self.assertTrue(model.closed)

    async def test_ends_with_a_single_error_when_it_fails_midway(self):
        with self.assertLogs("helpdesk.suggestion", "WARNING"):
            events = await collect(FakeModel("Olá", ModelUnavailable("reply-suggestion")))

        self.assertEqual(events, ['data: {"chunk": "Olá"}\n\n', ERROR])

    async def test_ends_with_an_error_when_the_model_goes_silent(self):
        model = FakeModel("Olá", 5, "tarde demais")

        with patch.object(suggestion, "SILENCE_SECONDS", 0.01):
            with self.assertLogs("helpdesk.suggestion", "WARNING"):
                events = await collect(model)

        self.assertEqual(events, ['data: {"chunk": "Olá"}\n\n', ERROR])
        self.assertTrue(model.closed)

    async def test_closes_the_generation_when_the_client_leaves(self):
        model = FakeModel("Olá", "resto")
        events = await suggestion.suggest(model, "TK-1", "Olá")

        await anext(events)
        await events.aclose()

        self.assertTrue(model.closed)

    def test_answers_before_the_edge_gives_up(self):
        self.assertLess(suggestion.FIRST_CHUNK_SECONDS, 30)
        self.assertLess(suggestion.SILENCE_SECONDS, 30)


if __name__ == "__main__":
    unittest.main()
