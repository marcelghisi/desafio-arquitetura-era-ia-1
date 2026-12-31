import asyncio
import json
import unittest
from datetime import date
from unittest.mock import patch

from fastapi import HTTPException

from helpdesk import report
from helpdesk.ports import ModelUnavailable

DAY = date(2026, 8, 1)


class FakeTickets:
    def __init__(self, amount: int):
        self.amount = amount

    def in_period(self, start: date, end: date) -> list[dict]:
        return [{"id": f"TK-{n}", "text": "texto"} for n in range(self.amount)]


class FakeModel:
    """Responde um tema por lote, com o primeiro ticket do lote como exemplo."""

    def __init__(self, delay=lambda first: 0, failure: Exception | None = None):
        self.delay = delay
        self.failure = failure
        self.active = self.peak = self.cancelled = 0
        self.calls = []

    async def complete(self, capability: str, task: str, content: str) -> str:
        self.calls.append((capability, task))
        lines = content.splitlines()
        first = lines[0].split("]")[0].removeprefix("[TK-")
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            await asyncio.sleep(self.delay(int(first)))
        except asyncio.CancelledError:
            self.cancelled += 1
            raise
        finally:
            self.active -= 1
        if self.failure and first == "0":
            raise self.failure
        return json.dumps({"topics": [{"topic": "Atraso", "count": len(lines), "examples": [f"TK-{first}"]}]})


async def finish(model, amount: int) -> report.ReportRequest:
    request = report.Reports(model, FakeTickets(amount)).request(DAY, DAY)
    await request.task
    return request


class ReportsTest(unittest.IsolatedAsyncioTestCase):
    async def test_goes_from_pending_to_running_to_done(self):
        reports = report.Reports(FakeModel(delay=lambda first: 0.02 if first else 0.2), FakeTickets(200))
        request = reports.request(DAY, DAY)
        self.assertEqual((request.state, request.result), ("pending", None))

        await asyncio.sleep(0.1)
        self.assertEqual((request.state, request.done, request.total), ("running", 50, 200))
        self.assertIs(reports.find(request.id), request)

        await request.task
        self.assertEqual((request.state, request.done), ("done", 200))
        self.assertEqual(request.result.total_tickets, 200)

    async def test_joins_the_batches_in_the_order_of_the_tickets(self):
        # O primeiro lote é o último a responder.
        request = await finish(FakeModel(delay=lambda first: 0.05 if first == 0 else 0), 700)

        topic = request.result.topics[0]
        self.assertEqual((topic.count, topic.examples), (700, ["TK-0", "TK-150", "TK-300"]))

    async def test_runs_at_most_17_calls_at_the_same_time(self):
        model = FakeModel(delay=lambda first: 0.01)

        await finish(model, 5000)

        self.assertEqual(model.calls, [("topics-report", "topics")] * 34)
        self.assertEqual(model.peak, 17)

    async def test_fails_and_cancels_the_other_batches_when_one_fails(self):
        cases = {
            "O serviço de IA está indisponível no momento": ModelUnavailable("topics-report"),
            "O relatório não pôde ser gerado": KeyError("topics"),
        }
        for reason, failure in cases.items():
            with self.subTest(reason):
                model = FakeModel(delay=lambda first: 5 if first else 0, failure=failure)
                with self.assertLogs("helpdesk.report", "WARNING"):
                    request = await asyncio.wait_for(finish(model, 450), timeout=1)

                self.assertEqual((request.state, request.reason, request.result), ("failed", reason, None))
                self.assertEqual(model.cancelled, 2)

    async def test_fails_when_the_deadline_expires(self):
        with patch.object(report, "DEADLINE_SECONDS", 0.05):
            with self.assertLogs("helpdesk.report", "WARNING"):
                request = await finish(FakeModel(delay=lambda first: 5), 300)

        self.assertEqual(request.state, "failed")
        self.assertEqual(request.reason, "O serviço de IA não respondeu dentro do prazo")
        self.assertLess(report.DEADLINE_SECONDS, 60)

    async def test_fails_when_the_tickets_cannot_be_read(self):
        class BrokenTickets:
            def in_period(self, start: date, end: date) -> list[dict]:
                raise OSError("arquivo ausente")

        request = report.Reports(FakeModel(), BrokenTickets()).request(DAY, DAY)
        with self.assertLogs("helpdesk.report", "WARNING"):
            await request.task

        self.assertEqual((request.state, request.reason), ("failed", "O relatório não pôde ser gerado"))

    async def test_an_empty_period_does_not_call_the_model(self):
        model = FakeModel()

        request = await finish(model, 0)

        self.assertEqual((request.state, request.result.total_tickets, request.result.topics), ("done", 0, []))
        self.assertEqual(model.calls, [])

    async def test_rejects_an_inverted_period_before_accepting(self):
        with self.assertRaises(HTTPException) as raised:
            report.Reports(FakeModel(), FakeTickets(1)).request(date(2026, 8, 2), DAY)

        self.assertEqual(raised.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
