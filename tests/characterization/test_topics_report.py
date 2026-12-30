import pytest
from checks import assert_response, assert_validation_error, expected

ROUTE = "/reports/topics"


@pytest.mark.parametrize("start, end, name", [
    # 157 tickets: passa de 150, então o relatório junta o resultado de dois lotes.
    pytest.param("2026-08-18", "2026-08-18", "topics_two_batches", id="one-day-two-batches"),
    # Não há tickets em julho: só o dia 1º de agosto entra na conta.
    pytest.param("2026-07-31", "2026-08-01", "topics_partial_period", id="partially-covered-period"),
])
def test_reports_topics(helpdesk, start, end, name):
    response = helpdesk.post(ROUTE, json={"start": start, "end": end})
    assert_response(response, 200, expected(name))


def test_reports_empty_period(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "2026-07-01", "end": "2026-07-02"})
    assert_response(response, 200, {"start": "2026-07-01", "end": "2026-07-02", "total_tickets": 0, "topics": []})


def test_rejects_inverted_period(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "2026-08-02", "end": "2026-08-01"})
    assert_response(response, 422, {"detail": "A data inicial é posterior à data final"})


def test_rejects_missing_end(helpdesk):
    assert_validation_error(helpdesk.post(ROUTE, json={"start": "2026-08-01"}), ("missing", ["body", "end"]))
