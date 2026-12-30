import pytest
from checks import assert_response, assert_validation_error

ROUTE = "/tickets/classification"


def test_classifies_ticket(helpdesk):
    response = helpdesk.post(ROUTE, json={
        "ticket_id": "TK-00042",
        "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente",
    })
    assert_response(response, 200, {"ticket_id": "TK-00042", "category": "delivery", "priority": "high"})


@pytest.mark.parametrize("ticket, error", [
    pytest.param({"ticket_id": "TK-00042", "text": ""}, ("string_too_short", ["body", "text"]), id="empty-text"),
    pytest.param({"text": "Meu pedido não chegou"}, ("missing", ["body", "ticket_id"]), id="missing-ticket-id"),
])
def test_rejects_invalid_ticket(helpdesk, ticket, error):
    assert_validation_error(helpdesk.post(ROUTE, json=ticket), error)
