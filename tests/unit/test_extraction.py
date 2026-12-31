import json
import unittest

from fastapi import HTTPException

from helpdesk import extraction


class FakeModel:
    def __init__(self, answer: dict):
        self.answer = json.dumps(answer)
        self.calls = []

    def complete(self, capability: str, task: str, content: str) -> str:
        self.calls.append((capability, task, content))
        return self.answer


class ExtractTest(unittest.TestCase):
    def test_returns_the_order_data_of_the_ticket(self):
        model = FakeModel({"order_number": "#605065", "product": "cafeteira"})

        result = extraction.extract(model, "TK-1", "Pedido #605065, cafeteira")

        self.assertEqual(
            result.model_dump(),
            {"ticket_id": "TK-1", "order_number": "#605065", "product": "cafeteira"},
        )

    def test_accepts_a_ticket_without_order_data(self):
        model = FakeModel({"order_number": None, "product": None})

        result = extraction.extract(model, "TK-1", "Olá")

        self.assertEqual(
            result.model_dump(), {"ticket_id": "TK-1", "order_number": None, "product": None}
        )

    def test_asks_for_the_logical_capability(self):
        model = FakeModel({"order_number": None, "product": None})

        extraction.extract(model, "TK-1", "Olá")

        self.assertEqual(model.calls, [("order-extraction", "extract", "Olá")])

    def test_rejects_an_order_number_in_another_format(self):
        for order_number in ("605065", "#60506", "#6050651", "NF 530720"):
            with self.subTest(order_number=order_number):
                model = FakeModel({"order_number": order_number, "product": None})

                with self.assertRaises(HTTPException) as raised:
                    extraction.extract(model, "TK-1", "Olá")

                self.assertEqual(raised.exception.status_code, 502)
                self.assertEqual(raised.exception.detail, "Número de pedido em formato inválido")


if __name__ == "__main__":
    unittest.main()
