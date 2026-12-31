"""Garante no gateway a chave da aplicação, restrita às capacidades do helpdesk e aos seus fallbacks."""

import json
import os
import sys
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


def main():
    key = os.environ["GATEWAY_API_KEY"]
    exists = key_exists(key)
    call("POST", "/key/update" if exists else "/key/generate", {"key": key, "models": CAPABILITIES + FALLBACKS})
    print("Chave da aplicação", "atualizada." if exists else "criada.")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as error:
        # hazard: o corpo do erro pode repetir a chave enviada, então só o status vai para o log.
        sys.exit(f"O gateway recusou a criação da chave: HTTP {error.code} em {urllib.parse.urlsplit(error.url).path}.")
    except OSError as error:
        sys.exit(f"Não foi possível falar com o gateway em {os.environ['GATEWAY_URL']}: {error}")
