import json
import time

import pytest
from checks import assert_validation_error, expected

ROUTE = "/tickets/reply-suggestion"


TICKET = {
    "ticket_id": "TK-00042",
    "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente",
}


def read_events(response):
    name = "chunk"
    for line in response.iter_lines():
        if line.startswith("event: "):
            name = line.removeprefix("event: ")
        elif line.startswith("data: "):
            yield name, json.loads(line.removeprefix("data: "))
            name = "chunk"


def test_streams_the_reply(helpdesk):
    arrivals = []
    start = time.monotonic()
    with helpdesk.stream("POST", ROUTE, json=TICKET) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        for event in read_events(response):
            arrivals.append((time.monotonic() - start, event))

    events = [event for _, event in arrivals]
    before = expected("reply_suggestion")
    assert "".join(data["chunk"] for name, data in events[:-1]) == before["suggestion"]
    assert {name for name, _ in events[:-1]} == {"chunk"}
    assert events[-1] == ("end", {"ticket_id": before["ticket_id"]})

    first, last = arrivals[0][0], arrivals[-1][0]
    assert first <= 1.5
    assert first < last / 2


@pytest.mark.parametrize("ticket, error", [
    pytest.param({"ticket_id": "TK-00042", "text": ""}, ("string_too_short", ["body", "text"]), id="empty-text"),
    pytest.param({"text": "Meu pedido não chegou"}, ("missing", ["body", "ticket_id"]), id="missing-ticket-id"),
])
def test_rejects_invalid_ticket(helpdesk, ticket, error):
    assert_validation_error(helpdesk.post(ROUTE, json=ticket), error)
