from scenario import ANTHROPIC, CLAUDE_LARGE, TICKET


def test_failure_in_the_middle_arrives_as_a_single_error_event(helpdesk, provider):
    provider.fail([ANTHROPIC], "midstream_error")

    outcome = helpdesk.suggest(only_first_chunk=False)

    assert outcome.status == 200
    *chunks, last = outcome.body
    assert chunks
    assert {name for name, _ in chunks} == {"chunk"}
    assert last == ("error", {"ticket_id": TICKET["ticket_id"], "message": "A geração foi interrompida"})
    # Depois do primeiro trecho não há repetição nem troca de modelo.
    assert provider.calls("suggest") == [(CLAUDE_LARGE, 500)]
