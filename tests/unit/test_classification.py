import json
import unittest

from fastapi import HTTPException

from helpdesk import classification


class FakeModel:
    def __init__(self, answer: dict):
        self.answer = json.dumps(answer)
        self.calls = []

    def complete(self, capability: str, task: str, content: str) -> str:
        self.calls.append((capability, task, content))
        return self.answer


class ClassifyTest(unittest.TestCase):
    def test_returns_the_classification_of_the_ticket(self):
        model = FakeModel({"category": "payment", "priority": "high"})

        result = classification.classify(model, "TK-1", "Fui cobrado duas vezes")

        self.assertEqual(
            result.model_dump(), {"ticket_id": "TK-1", "category": "payment", "priority": "high"}
        )

    def test_asks_for_the_logical_capability(self):
        model = FakeModel({"category": "other", "priority": "low"})

        classification.classify(model, "TK-1", "Olá")

        self.assertEqual(model.calls, [("ticket-classification", "classify", "Olá")])

    def test_rejects_values_outside_the_lists(self):
        answers = {
            "category": {"category": "billing", "priority": "low"},
            "priority": {"category": "payment", "priority": "urgent"},
        }
        for field, answer in answers.items():
            with self.subTest(field=field):
                with self.assertRaises(HTTPException) as raised:
                    classification.classify(FakeModel(answer), "TK-1", "Olá")

                self.assertEqual(raised.exception.status_code, 502)
                self.assertEqual(
                    raised.exception.detail, "Classificação fora dos valores permitidos"
                )


if __name__ == "__main__":
    unittest.main()
