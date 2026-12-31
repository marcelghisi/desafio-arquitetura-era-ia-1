import asyncio
import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from helpdesk import extraction


class FakeModel:
    def __init__(self, answer: dict):
        self.answer = json.dumps(answer)
        self.calls = []

    async def complete(self, capability: str, task: str, content: str) -> str:
        self.calls.append((capability, task, content))
        return self.answer


class ExtractTest(unittest.IsolatedAsyncioTestCase):
    async def test_returns_the_order_data_of_the_ticket(self):
        model = FakeModel({"order_number": "#605065", "product": "cafeteira"})

        result = await extraction.extract(model, "TK-1", "Pedido #605065, cafeteira")

        self.assertEqual(
            result.model_dump(),
            {"ticket_id": "TK-1", "order_number": "#605065", "product": "cafeteira"},
        )

    async def test_accepts_a_ticket_without_order_data(self):
        model = FakeModel({"order_number": None, "product": None})

        result = await extraction.extract(model, "TK-1", "Olá")

        self.assertEqual(
            result.model_dump(), {"ticket_id": "TK-1", "order_number": None, "product": None}
        )

    async def test_asks_for_the_logical_capability(self):
        model = FakeModel({"order_number": None, "product": None})

        await extraction.extract(model, "TK-1", "Olá")

        self.assertEqual(model.calls, [("order-extraction", "extract", "Olá")])

    async def test_rejects_an_order_number_in_another_format(self):
        for order_number in ("605065", "#60506", "#6050651", "NF 530720"):
            with self.subTest(order_number=order_number):
                model = FakeModel({"order_number": order_number, "product": None})

                with self.assertRaises(HTTPException) as raised:
                    await extraction.extract(model, "TK-1", "Olá")

                self.assertEqual(raised.exception.status_code, 502)
                self.assertEqual(raised.exception.detail, "Número de pedido em formato inválido")

    async def test_gives_up_when_the_deadline_expires(self):
        class StuckModel:
            async def complete(self, capability: str, task: str, content: str) -> str:
                await asyncio.sleep(5)

        with patch.object(extraction, "DEADLINE_SECONDS", 0.01):
            with self.assertRaises(TimeoutError):
                await extraction.extract(StuckModel(), "TK-1", "Olá")

    def test_leaves_room_before_the_limit_of_15_seconds(self):
        self.assertEqual(extraction.DEADLINE_SECONDS, 12)


if __name__ == "__main__":
    unittest.main()
