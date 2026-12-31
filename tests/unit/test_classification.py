import asyncio
import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from helpdesk import classification


class FakeModel:
    def __init__(self, answer: dict):
        self.answer = json.dumps(answer)
        self.calls = []

    async def complete(self, capability: str, task: str, content: str) -> str:
        self.calls.append((capability, task, content))
        return self.answer


class ClassifyTest(unittest.IsolatedAsyncioTestCase):
    async def test_returns_the_classification_of_the_ticket(self):
        model = FakeModel({"category": "payment", "priority": "high"})

        result = await classification.classify(model, "TK-1", "Fui cobrado duas vezes")

        self.assertEqual(
            result.model_dump(), {"ticket_id": "TK-1", "category": "payment", "priority": "high"}
        )

    async def test_asks_for_the_logical_capability(self):
        model = FakeModel({"category": "other", "priority": "low"})

        await classification.classify(model, "TK-1", "Olá")

        self.assertEqual(model.calls, [("ticket-classification", "classify", "Olá")])

    async def test_rejects_values_outside_the_lists(self):
        answers = {
            "category": {"category": "billing", "priority": "low"},
            "priority": {"category": "payment", "priority": "urgent"},
        }
        for field, answer in answers.items():
            with self.subTest(field=field):
                with self.assertRaises(HTTPException) as raised:
                    await classification.classify(FakeModel(answer), "TK-1", "Olá")

                self.assertEqual(raised.exception.status_code, 502)
                self.assertEqual(
                    raised.exception.detail, "Classificação fora dos valores permitidos"
                )

    async def test_gives_up_when_the_deadline_expires(self):
        class StuckModel:
            async def complete(self, capability: str, task: str, content: str) -> str:
                await asyncio.sleep(5)

        with patch.object(classification, "DEADLINE_SECONDS", 0.01):
            with self.assertRaises(TimeoutError):
                await classification.classify(StuckModel(), "TK-1", "Olá")

    def test_leaves_room_before_the_limit_of_15_seconds(self):
        self.assertEqual(classification.DEADLINE_SECONDS, 12)


if __name__ == "__main__":
    unittest.main()
