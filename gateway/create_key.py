"""Garante no gateway a chave da aplicação e as duas chaves do roteiro de governança."""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

CAPABILITIES = ["ticket-classification", "order-extraction", "reply-suggestion", "topics-report"]
# hazard: o gateway pula em silêncio o fallback que a chave não pode usar. A lista acompanha o config.yaml.
FALLBACKS = [
    "ticket-classification-equivalent",
    "ticket-classification-weak",
    "order-extraction-equivalent",
    "reply-suggestion-equivalent",
    "reply-suggestion-weak",
    "topics-report-equivalent",
    "topics-report-weak",
]
# hazard: o gateway grava o gasto no banco a cada 10 a 15 s. Zerado antes disso, o gasto pendente reaparece.
SPEND_WRITE_SECONDS = 16


def call(method, path, body=None):
    request = urllib.request.Request(
        os.environ["GATEWAY_URL"] + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": f"Bearer {os.environ['LITELLM_MASTER_KEY']}",
            "Content-Type": "application/json",
        },
        method=method,
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def key_exists(key):
    try:
        call("GET", "/key/info?" + urllib.parse.urlencode({"key": key}))
        return True
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise


def ensure_key(name, variable, settings):
    key = os.environ[variable]
    exists = key_exists(key)
    call("POST", "/key/update" if exists else "/key/generate", {"key": key, **settings})
    print(f"Chave {name}", "atualizada." if exists else "criada.")


def main():
    ensure_key(
        "da aplicação",
        "GATEWAY_API_KEY",
        {
            "models": CAPABILITIES + FALLBACKS,
            "max_budget": 100,
            "budget_duration": "1mo",
            "rpm_limit": 600,
        },
    )
    ensure_key(
        "de demonstração do limite",
        "GATEWAY_RATE_DEMO_KEY",
        {"models": ["ticket-classification"], "rpm_limit": 2},
    )
    # why: só o gasto da demonstração volta a zero, para o roteiro ser repetível. O da aplicação se acumula.
    if key_exists(os.environ["GATEWAY_BUDGET_DEMO_KEY"]):
        time.sleep(SPEND_WRITE_SECONDS)
    ensure_key(
        "de demonstração do orçamento",
        "GATEWAY_BUDGET_DEMO_KEY",
        {"models": ["ticket-classification"], "max_budget": 0.0001, "spend": 0},
    )


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as error:
        # hazard: o corpo do erro pode repetir a chave enviada, então só o status vai para o log.
        sys.exit(f"O gateway recusou a criação das chaves: HTTP {error.code} em {urllib.parse.urlsplit(error.url).path}.")
    except OSError as error:
        sys.exit(f"Não foi possível falar com o gateway em {os.environ['GATEWAY_URL']}: {error}")
