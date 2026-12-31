"""Tabela de fallback: quem responde por feature, e quantas vezes cada destino é chamado."""
import pytest
from scenario import (
    ANTHROPIC, BOTH_LARGE, CLAUDE_LARGE, CLAUDE_MINI, GPT_LARGE, GPT_MINI, OPENAI, UNAVAILABLE, together,
)


def run_all(helpdesk, provider):
    outcomes = together(
        classify=helpdesk.classify, extract=helpdesk.extract, suggest=helpdesk.suggest, topics=helpdesk.report
    )
    calls = {task: provider.calls(task) for task in outcomes}
    return outcomes, calls


def statuses(outcomes):
    return {task: outcome.status for task, outcome in outcomes.items()}


# Uma repetição depois de error_500, nenhuma depois de timeout.
@pytest.mark.parametrize("mode, failed", [("error_500", [500, 500]), ("timeout", [504])])
def test_openai_down(helpdesk, provider, mode, failed):
    provider.fail([OPENAI], mode)

    outcomes, calls = run_all(helpdesk, provider)

    assert statuses(outcomes) == {"classify": 200, "extract": 200, "suggest": 200, "topics": 200}
    fallback = [(GPT_LARGE, status) for status in failed] + [(CLAUDE_LARGE, 200)]
    untouched = [(CLAUDE_LARGE, 200)]
    assert calls == {"classify": fallback, "extract": fallback, "suggest": untouched, "topics": untouched}
    assert outcomes["classify"].seconds <= 15
    assert outcomes["extract"].seconds <= 15


@pytest.mark.parametrize("mode, failed", [("error_500", [500, 500]), ("timeout", [504])])
def test_anthropic_down(helpdesk, provider, mode, failed):
    provider.fail([ANTHROPIC], mode)

    outcomes, calls = run_all(helpdesk, provider)

    assert statuses(outcomes) == {"classify": 200, "extract": 200, "suggest": 200, "topics": 200}
    fallback = [(CLAUDE_LARGE, status) for status in failed] + [(GPT_LARGE, 200)]
    untouched = [(GPT_LARGE, 200)]
    assert calls == {"classify": untouched, "extract": untouched, "suggest": fallback, "topics": fallback}


@pytest.mark.parametrize("mode, failed", [("error_500", [500, 500]), ("timeout", [504])])
def test_both_large_models_down(helpdesk, provider, mode, failed):
    provider.fail(BOTH_LARGE, mode)

    outcomes, calls = run_all(helpdesk, provider)

    # A extração não aceita o modelo fraco: falha em vez de arriscar um número de pedido errado.
    assert statuses(outcomes) == {"classify": 200, "extract": 503, "suggest": 200, "topics": 200}
    assert outcomes["extract"].body == UNAVAILABLE
    gpt = [(GPT_LARGE, status) for status in failed]
    claude = [(CLAUDE_LARGE, status) for status in failed]
    assert calls == {
        "classify": gpt + claude + [(GPT_MINI, 200)],
        "extract": gpt + claude,
        "suggest": claude + gpt + [(CLAUDE_MINI, 200)],
        "topics": claude + gpt + [(CLAUDE_MINI, 200)],
    }
