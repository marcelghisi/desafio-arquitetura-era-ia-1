"""Regra de comparação da suíte.

O que a aplicação escreve é comparado por inteiro. Nos 422 gerados pelo pydantic,
só status, tipo e campo: o texto da mensagem é da biblioteca, não da aplicação.
"""
import json
from pathlib import Path

EXPECTED = Path(__file__).parent / "expected"


def assert_response(response, status, body):
    assert response.status_code == status, response.text
    assert response.json() == body


def assert_validation_error(response, *errors):
    assert response.status_code == 422, response.text
    body = response.json()
    assert list(body) == ["detail"]
    assert [(error["type"], error["loc"]) for error in body["detail"]] == list(errors)


def expected(name):
    """Corpo observado na v1 e guardado em expected/."""
    return json.loads((EXPECTED / f"{name}.json").read_text(encoding="utf-8"))
