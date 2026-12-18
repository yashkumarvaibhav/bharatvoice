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


def test_as_of_is_a_bank_ceiling(monkeypatch, verified):
    from datetime import date

    from app.calendar import as_of
    from dialogue.history import period

    monkeypatch.setenv("BV_AS_OF", "2026-07-14")
    row = verified.propose("last_debit", end=date(2027, 1, 1)).fields["transactions"][0]
    assert row["txn_date"] == date(2026, 7, 13)
    assert period("this month", as_of()) == (date(2026, 7, 1), as_of())
    assert period("पिछले सात दिन", as_of()) == (date(2026, 7, 8), as_of())
    assert period("is hafte", as_of()) == (date(2026, 7, 13), as_of())
