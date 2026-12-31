"""As recusas das chaves de demonstração acontecem no gateway, sem chegar ao provider."""
import os
import time

import httpx
import pytest


@pytest.fixture
def ask():
    with httpx.Client(base_url=os.environ["GATEWAY_URL"], timeout=30, trust_env=False) as client:
        def send(key: str) -> int:
            response = client.post(
                "/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": "ticket-classification",
                    "messages": [{"role": "user", "content": "TASK: classify\nFui cobrado duas vezes"}],
                },
            )
            return response.status_code

        yield send


def test_refuses_when_the_budget_is_spent(ask, provider):
    answers = [ask(os.environ["GATEWAY_BUDGET_DEMO_KEY"]) for _ in range(5)]

    assert answers[0] == 200
    assert answers[-1] == 422
    assert set(answers) == {200, 422}
    assert len(provider.calls()) == answers.count(200)


def test_refuses_above_the_rate_limit(ask, provider):
    key = os.environ["GATEWAY_RATE_DEMO_KEY"]
    # why: uma execução anterior pode ter usado a cota deste minuto
    deadline = time.monotonic() + 75
    while (first := ask(key)) == 429 and time.monotonic() < deadline:
        time.sleep(2)

    answers = [first] + [ask(key) for _ in range(3)]

    assert answers[0] == 200
    assert answers[2:] == [429, 429]
    assert len(provider.calls()) == answers.count(200)
