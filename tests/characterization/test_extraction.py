import pytest
from checks import assert_response, assert_validation_error

ROUTE = "/tickets/extraction"


@pytest.mark.parametrize("text, order_number, product", [
    pytest.param(
        "Meu pedido #481516 não chegou e já passou do prazo, urgente",
        "#481516", None, id="order-only",
    ),
    # A nota fiscal vem antes do pedido: um modelo mais fraco devolve o número dela.
    pytest.param(
        "Tenho aqui a nota fiscal 530720. O mouse sem fio veio quebrado na caixa, pedido #605065.",
        "#605065", "mouse sem fio", id="invoice-and-order",
    ),
    pytest.param("Vocês têm loja física?", None, None, id="no-order-no-product"),
])
def test_extracts_order_data(helpdesk, text, order_number, product):
    response = helpdesk.post(ROUTE, json={"ticket_id": "TK-00042", "text": text})
    assert_response(response, 200, {"ticket_id": "TK-00042", "order_number": order_number, "product": product})


@pytest.mark.parametrize("ticket, error", [
    pytest.param({"ticket_id": "TK-00042", "text": ""}, ("string_too_short", ["body", "text"]), id="empty-text"),
    pytest.param({"text": "Meu pedido não chegou"}, ("missing", ["body", "ticket_id"]), id="missing-ticket-id"),
])
def test_rejects_invalid_ticket(helpdesk, ticket, error):
    assert_validation_error(helpdesk.post(ROUTE, json=ticket), error)
