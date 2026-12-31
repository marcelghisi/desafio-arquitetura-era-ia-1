"""Com tudo fora do ar, cada feature devolve um erro explícito antes do corte de 30 s da borda."""
import pytest
from scenario import BOTH_PROVIDERS, TOO_LATE, UNAVAILABLE, together


@pytest.mark.parametrize("mode, classify_body", [
    ("error_500", UNAVAILABLE),
    ("timeout", UNAVAILABLE),
    # As esperas pedidas pelo provider somam mais que os 12 s da classificação.
    ("error_429", TOO_LATE),
])
def test_answers_with_an_error_in_time(helpdesk, provider, mode, classify_body):
    provider.fail(BOTH_PROVIDERS, mode)

    outcomes = together(classify=helpdesk.classify, extract=helpdesk.extract, suggest=helpdesk.suggest)

    assert {name: outcome.status for name, outcome in outcomes.items()} == {
        "classify": 503, "extract": 503, "suggest": 503,
    }
    assert outcomes["classify"].body == classify_body
    assert outcomes["extract"].body == UNAVAILABLE
    assert outcomes["suggest"].body == UNAVAILABLE
    assert outcomes["classify"].seconds <= 15
    assert outcomes["extract"].seconds <= 15
    assert outcomes["suggest"].seconds <= 25

    # why: depois do prazo da aplicação, o gateway ainda pode ter uma repetição na espera
    provider.settle(quiet_seconds=3)
