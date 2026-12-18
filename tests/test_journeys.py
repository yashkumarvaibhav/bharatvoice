import pytest

from control.local import LocalCall


@pytest.fixture
def ask(caller):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")

    def turn(text):
        view = call.step(call.cursor, "turn", text)
        if view["kind"] == "verify":
            assert not view["protected_speech"]
            view = call.step(call.cursor, "verify", caller.entry.code)
        return view

    turn.call = call
    yield turn
    call.close()


def test_history(ask):
    assert "₹786" in ask("Latest credit in my savings account")["text"]
    assert "₹2219" in ask("List debit transactions on July 13 for ₹2219")["text"]
    for q in [
        "Debit transactions on 14 July for ₹2219",
        "Any refund on July 13 for ₹2219?",
        "Salary credited in April?",
    ]:
        result = ask(q)
        assert "No match" in result["text"] and result["team"]
    assert "₹15672" in ask("Credit transactions in January")["text"]
    assert "₹90029" in ask("Show transactions above ₹8000 in July")["text"]
    assert ask("Has the merchant payment succeeded?")["team"] == "Payments"
