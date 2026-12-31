import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from helpdesk.gateway import Gateway
from helpdesk.ports import ModelUnavailable

ERROR_BODY = {"error": {"message": "Budget has been exceeded! Key=hash-da-chave", "code": "422"}}


class FakeGateway(HTTPServer):
    def __init__(self, status: int, body: dict | list[str]):
        super().__init__(("127.0.0.1", 0), Handler)
        self.status, self.body, self.received = status, body, []

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_port}/v1"

    def __enter__(self):
        threading.Thread(target=self.serve_forever, args=(0.01,), daemon=True).start()
        return self

    def __exit__(self, *_):
        self.shutdown()
        self.server_close()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers["Content-Length"])
        self.server.received.append(json.loads(self.rfile.read(size)))
        streaming = isinstance(self.server.body, list)
        body = ("".join(self.server.body) if streaming else json.dumps(self.server.body)).encode()
        self.send_response(self.server.status)
        self.send_header("Content-Type", "text/event-stream" if streaming else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


class CompleteTest(unittest.IsolatedAsyncioTestCase):
    async def test_returns_the_text_of_the_answer(self):
        answer = {"choices": [{"index": 0, "message": {"role": "assistant", "content": "pronto"}}]}
        with FakeGateway(200, answer) as server:
            text = await Gateway(server.url, "chave").complete("uma-capacidade", "classify", "Olá")

        self.assertEqual(text, "pronto")
        self.assertEqual(server.received[0]["model"], "uma-capacidade")
        self.assertEqual(
            server.received[0]["messages"], [{"role": "user", "content": "TASK: classify\nOlá"}]
        )

    async def test_converts_error_statuses_without_retrying(self):
        for status in (401, 422, 429, 500, 503):
            with self.subTest(status=status), FakeGateway(status, ERROR_BODY) as server:
                with self.assertLogs("helpdesk.gateway", "WARNING") as logs:
                    with self.assertRaises(ModelUnavailable):
                        await Gateway(server.url, "chave").complete("uma-capacidade", "classify", "Olá")

                self.assertEqual(len(server.received), 1)
                self.assertIn(f"status={status}", logs.output[0])
                self.assertIn("capacidade=uma-capacidade", logs.output[0])

    async def test_does_not_expose_the_body_of_the_error(self):
        with FakeGateway(422, ERROR_BODY) as server:
            with self.assertLogs("helpdesk.gateway", "WARNING") as logs:
                with self.assertRaises(ModelUnavailable) as raised:
                    await Gateway(server.url, "chave").complete("uma-capacidade", "classify", "Olá")

        for text in (*logs.output, str(raised.exception)):
            self.assertNotIn("Budget", text)
            self.assertNotIn("hash-da-chave", text)

    async def test_converts_a_connection_failure(self):
        with FakeGateway(200, {}) as server:
            url = server.url

        with self.assertLogs("helpdesk.gateway", "WARNING") as logs:
            with self.assertRaises(ModelUnavailable):
                await Gateway(url, "chave").complete("uma-capacidade", "classify", "Olá")

        self.assertIn("tipo=APIConnectionError", logs.output[0])


def chunk(text: str | None) -> str:
    choices = [] if text is None else [{"index": 0, "delta": {"content": text}}]
    return f"data: {json.dumps({'choices': choices})}\n\n"


class StreamTest(unittest.IsolatedAsyncioTestCase):
    async def test_yields_only_chunks_with_text(self):
        body = [chunk("Olá"), chunk(""), chunk(None), chunk("!"), "data: [DONE]\n\n"]
        with FakeGateway(200, body) as server:
            chunks = [c async for c in Gateway(server.url, "chave").stream("uma-capacidade", "suggest", "Oi")]

        self.assertEqual(chunks, ["Olá", "!"])
        self.assertTrue(server.received[0]["stream"])

    async def test_converts_a_failure_in_the_middle_of_the_stream(self):
        body = [chunk("Olá"), f"data: {json.dumps(ERROR_BODY)}\n\n"]
        received = []
        with FakeGateway(200, body) as server:
            with self.assertLogs("helpdesk.gateway", "WARNING") as logs:
                with self.assertRaises(ModelUnavailable):
                    async for text in Gateway(server.url, "chave").stream("uma-capacidade", "suggest", "Oi"):
                        received.append(text)

        self.assertEqual(received, ["Olá"])
        self.assertNotIn("Budget", logs.output[0])

    async def test_converts_a_refusal_before_the_stream(self):
        with FakeGateway(429, ERROR_BODY) as server:
            with self.assertLogs("helpdesk.gateway", "WARNING"):
                with self.assertRaises(ModelUnavailable):
                    await anext(Gateway(server.url, "chave").stream("uma-capacidade", "suggest", "Oi"))

        self.assertEqual(len(server.received), 1)


if __name__ == "__main__":
    unittest.main()
