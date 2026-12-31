import re
import time

import pytest
from checks import assert_response, assert_validation_error, expected

ROUTE = "/reports/topics"
NOT_FOUND = {"detail": "Relatório não encontrado"}


def request_report(helpdesk, start, end):
    """Pede o relatório e devolve a URL de status."""
    response = helpdesk.post(ROUTE, json={"start": start, "end": end})
    assert response.status_code == 202, response.text
    assert response.content == b""
    assert int(response.headers["retry-after"]) > 0
    assert re.fullmatch(ROUTE + r"/status/\w+", response.headers["location"])
    return response.headers["location"]


def wait_for_result(helpdesk, status_url):
    """Consulta o status até o 303 e devolve a URL do resultado."""
    for _ in range(300):
        response = helpdesk.get(status_url)
        if response.status_code == 303:
            return response.headers["location"]
        assert response.status_code == 200, response.text
        assert response.json()["state"] in ("pending", "running"), response.text
        time.sleep(0.2)
    pytest.fail("O relatório não terminou em 60 s")


@pytest.mark.parametrize("start, end, name", [
    # 157 tickets: passa de 150, então o relatório junta o resultado de dois lotes.
    pytest.param("2026-08-18", "2026-08-18", "topics_two_batches", id="one-day-two-batches"),
    # Não há tickets em julho: só o dia 1º de agosto entra na conta.
    pytest.param("2026-07-31", "2026-08-01", "topics_partial_period", id="partially-covered-period"),
])
def test_reports_topics(helpdesk, start, end, name):
    result_url = wait_for_result(helpdesk, request_report(helpdesk, start, end))
    assert_response(helpdesk.get(result_url), 200, expected(name))


def test_reports_empty_period(helpdesk):
    result_url = wait_for_result(helpdesk, request_report(helpdesk, "2026-07-01", "2026-07-02"))
    assert_response(helpdesk.get(result_url), 200, {"start": "2026-07-01", "end": "2026-07-02", "total_tickets": 0, "topics": []})


def test_shows_progress_and_hides_the_result_until_it_is_done(helpdesk):
    status_url = request_report(helpdesk, "2026-08-18", "2026-08-18")
    time.sleep(0.5)

    assert_response(helpdesk.get(status_url), 200, {"state": "running", "progress": "0/157"})
    assert_response(helpdesk.get(status_url.replace("/status", "")), 404, NOT_FOUND)


@pytest.mark.parametrize("url", [f"{ROUTE}/status/desconhecido", f"{ROUTE}/desconhecido"])
def test_does_not_find_an_unknown_report(helpdesk, url):
    assert_response(helpdesk.get(url), 404, NOT_FOUND)


def test_rejects_inverted_period(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "2026-08-02", "end": "2026-08-01"})
    assert_response(response, 422, {"detail": "A data inicial é posterior à data final"})


def test_rejects_missing_end(helpdesk):
    assert_validation_error(helpdesk.post(ROUTE, json={"start": "2026-08-01"}), ("missing", ["body", "end"]))
