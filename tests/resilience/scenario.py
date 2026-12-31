"""Provoca falhas no provider simulado e observa quem respondeu, em /admin/calls."""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import httpx

GPT_LARGE, GPT_MINI = "gpt-fake-large", "gpt-fake-mini"
CLAUDE_LARGE, CLAUDE_MINI = "claude-fake-large", "claude-fake-mini"
OPENAI, ANTHROPIC = {"provider": "openai"}, {"provider": "anthropic"}
BOTH_PROVIDERS = [OPENAI, ANTHROPIC]
BOTH_LARGE = [{**OPENAI, "model": GPT_LARGE}, {**ANTHROPIC, "model": CLAUDE_LARGE}]

UNAVAILABLE = {"detail": "O serviço de IA está indisponível no momento"}
TOO_LATE = {"detail": "O serviço de IA não respondeu dentro do prazo"}

TICKET = {"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}


@dataclass
class Outcome:
    status: int
    body: object
    seconds: float


class Provider:
    def __init__(self, url: str):
        self._client = httpx.Client(base_url=url, trust_env=False)

    def fail(self, targets: list[dict], mode: str) -> None:
        for target in targets:
            self._client.post("/admin/failures", json={**target, "mode": mode}).raise_for_status()

    def calls(self, task: str | None = None) -> list[tuple[str, int]]:
        """Modelo e status de cada chamada, na ordem de chegada."""
        records = self._client.get("/admin/calls", params={"last": 5000}).raise_for_status().json()
        return [(c["model"], c["status"]) for c in reversed(records) if task in (None, c["task"])]

    def reset(self) -> None:
        self._client.post("/admin/reset").raise_for_status()

    def settle(self, quiet_seconds: float = 1) -> None:
        """Volta ao normal e espera as chamadas atrasadas, que apareceriam no próximo cenário."""
        self.reset()
        seen, since = len(self.calls()), time.monotonic()
        while time.monotonic() - since < quiet_seconds:
            time.sleep(0.2)
            if len(self.calls()) != seen:
                seen, since = len(self.calls()), time.monotonic()
        self.reset()


class Helpdesk:
    def __init__(self, url: str):
        # Acima dos 30 s da borda: um corte precisa aparecer como 504, não como timeout do teste.
        self._client = httpx.Client(base_url=url, timeout=60, trust_env=False)

    def classify(self) -> Outcome:
        return self._post("/tickets/classification")

    def extract(self) -> Outcome:
        return self._post("/tickets/extraction")

    def suggest(self, only_first_chunk: bool = True) -> Outcome:
        """No sucesso, o corpo é a lista de eventos (nome, dados)."""
        start, events, name = time.monotonic(), [], "chunk"
        with self._client.stream("POST", "/tickets/reply-suggestion", json=TICKET) as response:
            if response.status_code != 200:
                response.read()
                return Outcome(response.status_code, body_of(response), time.monotonic() - start)
            for line in response.iter_lines():
                if line.startswith("event: "):
                    name = line.removeprefix("event: ")
                elif line.startswith("data: "):
                    events.append((name, json.loads(line.removeprefix("data: "))))
                    name = "chunk"
                    if only_first_chunk:
                        break
        return Outcome(200, events, time.monotonic() - start)

    def report(self, start: str = "2026-08-01", end: str = "2026-08-01") -> Outcome:
        """O status é o do resultado, ou 200 com o estado failed. O período padrão cabe em um lote."""
        began = time.monotonic()
        accepted = self._client.post("/reports/topics", json={"start": start, "end": end})
        assert accepted.status_code == 202, accepted.text
        while time.monotonic() - began < 70:
            response = self._client.get(accepted.headers["location"])
            if response.status_code == 303:
                response = self._client.get(response.headers["location"])
                break
            if response.status_code != 200 or response.json()["state"] == "failed":
                break
            time.sleep(0.5)
        return Outcome(response.status_code, body_of(response), time.monotonic() - began)

    def _post(self, route: str) -> Outcome:
        start = time.monotonic()
        response = self._client.post(route, json=TICKET)
        return Outcome(response.status_code, body_of(response), time.monotonic() - start)


def body_of(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError:
        return response.text


def together(**actions) -> dict[str, Outcome]:
    """Exercita features diferentes no mesmo cenário. /admin/calls separa as chamadas por tarefa."""
    with ThreadPoolExecutor(len(actions)) as pool:
        futures = {name: pool.submit(action) for name, action in actions.items()}
        return {name: future.result() for name, future in futures.items()}
