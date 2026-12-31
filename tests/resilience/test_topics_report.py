"""O mês inteiro, com 34 lotes: termina pelo outro provider ou falha com motivo em até 60 s."""
from collections import Counter

from scenario import ANTHROPIC, BOTH_PROVIDERS, CLAUDE_LARGE, GPT_LARGE, UNAVAILABLE

MONTH = {"start": "2026-08-01", "end": "2026-08-31"}


def test_finishes_with_the_primary_provider_stuck(helpdesk, provider):
    provider.fail([ANTHROPIC], "timeout")

    outcome = helpdesk.report(**MONTH)

    assert outcome.status == 200
    assert outcome.body["total_tickets"] == 5000
    assert sum(topic["count"] for topic in outcome.body["topics"]) == 5000
    assert Counter(provider.calls("topics")) == {(CLAUDE_LARGE, 504): 34, (GPT_LARGE, 200): 34}


def test_fails_with_a_reason_when_both_providers_are_down(helpdesk, provider):
    provider.fail(BOTH_PROVIDERS, "error_500")

    outcome = helpdesk.report(**MONTH)

    assert outcome.body == {"state": "failed", "reason": UNAVAILABLE["detail"]}
    assert outcome.seconds <= 60
