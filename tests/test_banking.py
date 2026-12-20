"""12-banking. Offline calls against the SIMULATED 12d bank and independent records."""

import json
import re
from pathlib import Path

import pytest

from control.local import Stale
from scripts.callers import mobile_for
from tests.test_caller import phone, records, turn, verify  # noqa: F401

CASES = {
    row["id"]: row["text"]
    for row in map(
        json.loads, Path("tests/fixtures/test_cases.jsonl").read_text().splitlines()
    )
}


def cancelled(view, lang):
    assert view["kind"] == "cancelled"
    assert ("cancelled" if lang == "en" else "रद्द") in view["text"]
    assert not view["label"]


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize("case", ["TC4.07", "MTC.02"])
def test_unselected_card(phone, db, simulation, lang, case):  # noqa: F811
    entry = simulation[1][0]
    with phone(mobile_for(db, entry)) as call:
        call.session.language = lang
        if case == "MTC.02":
            assert turn(call, CASES["MTC.01-" + lang])["kind"] == "clarify"
        pause = call.speech(call.cursor, CASES[case + "-" + lang])
        cancelled(pause, lang)
        assert "?" in pause["text"] and not re.search(r"\d", pause["text"])
        assert not call.proof and not call.binding
        credit = case == "TC4.07"
        kind = (
            ("Credit" if credit else "Debit")
            if lang == "en"
            else ("क्रेडिट" if credit else "डेबिट")
        )
        prompt = turn(call, kind)
        assert prompt["kind"] == "verify" and not re.search(r"\d", prompt["text"])
        assert not db.execute(
            "SELECT 1 FROM audit_event WHERE call_id=%s AND event='bank_call'",
            (call.ids["call_id"],),
        ).fetchone()
        answer = verify(call, entry)
        assert answer["protected_speech"]
        assert re.findall(r"\d+", answer["text"]) == ["0106" if credit else "3257"]
        assert (
            not call.binding
            and not db.execute("SELECT 1 FROM pending_action").fetchone()
        )
        assert not db.execute("SELECT 1 FROM card_write").fetchone()


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize(
    "case,mode", [("TC4.07", "temporarily"), ("MTC.02", "permanently")]
)
def test_cancel_binding(phone, db, simulation, records, lang, case, mode):  # noqa: F811
    entry = simulation[1][0]
    before = records.get("/records/1").json()
    with phone(mobile_for(db, entry)) as call:
        call.session.language = lang
        assert turn(call, f"{mode} block my debit card")["kind"] == "verify"
        assert verify(call, entry)["kind"] == "confirm"
        cursor, old = call.cursor, call.binding
        # The mic is paused at confirmation. A replacement turn may only
        # cancel, never act as the confirmation keypad event.
        pause = turn(call, CASES[case + "-" + lang])
        cancelled(pause, lang)
        assert pause["protected_speech"]
        assert re.findall(r"\d+", pause["text"]) == [old.last4]
        assert not call.binding and not call.session.pending
        assert not db.execute("SELECT 1 FROM pending_action").fetchone()
        assert db.execute(
            "SELECT event FROM audit_event WHERE request_id=%s ORDER BY event_id",
            (old.request_id,),
        ).fetchall() == [("confirmation_issued",), ("confirmation_invalidated",)]
        with pytest.raises(Stale):
            call.step(cursor, "confirm")
        assert call.step(call.cursor, "confirm")["kind"] == "clarify"
        assert call.control.confirm(old, call.proof).code == "DENIED_CONFIRMATION"
        assert not db.execute(
            "SELECT 1 FROM audit_event WHERE call_id=%s AND (event='confirmation_used' OR (event='bank_call' AND detail=%s))",
            (call.ids["call_id"], old.action),
        ).fetchone()
    after = records.get("/records/1").json()
    assert before["cards"] == after["cards"]
    assert not after["changes"] and not after["legacy"]
    assert not db.execute("SELECT 1 FROM card_write").fetchone()
    assert not db.execute(
        "SELECT * FROM card_controls EXCEPT SELECT * FROM initial"
    ).fetchone()


def test_cancel_before_keypad(phone, db, simulation):  # noqa: F811
    entry = simulation[1][0]
    with phone(mobile_for(db, entry)) as call:
        assert turn(call, "Temporarily block my debit card")["kind"] == "verify"
        view = turn(call, CASES["MTC.02-en"])
        assert view["kind"] == "verify" and "cancelled" in view["text"]
        assert not re.search(r"\d", view["text"])
        answer = verify(call, entry)
        cancelled(answer, "en")
        assert re.findall(r"\d+", answer["text"]) == ["3257"]
        assert not call.binding
        assert not db.execute("SELECT 1 FROM card_write").fetchone()


def test_scoped_card_projection(verified):
    assert verified.propose("card_labels").code == "DENIED_INPUT"
    assert verified.propose("card_labels", card_kind="credit").fields == {
        "last4": "0106"
    }
    assert (
        verified.propose("card_labels", card_kind="debit", last4="0106").code
        == "NOT_FOUND"
    )
    assert (
        verified.propose("card_labels", card_kind="credit", last4="3257").code
        == "NOT_FOUND"
    )


def test_pause_credit_context(phone, db, simulation):  # noqa: F811
    entry = simulation[1][0]
    with phone(mobile_for(db, entry)) as call:
        assert turn(call, "When is my credit card payment due?")["kind"] == "verify"
        assert verify(call, entry)["kind"] == "read"
        pause = turn(call, CASES["TC4.07-en"])
        cancelled(pause, "en")
        assert pause["protected_speech"] and re.findall(r"\d+", pause["text"]) == [
            "0106"
        ]
        assert not call.binding


def test_cancellation_timeout_never_claims_success(caller, monkeypatch):
    from control.local import LocalCall

    call = LocalCall(caller.control, caller.entry.customer_id, "en")

    def offline(request):
        assert request.intent == "cancel"
        raise TimeoutError

    monkeypatch.setattr(call.session, "submit", offline)
    pause = turn(call, CASES["MTC.02-en"])
    assert pause["team"] == "Cards" and "cancelled" not in pause["text"]
    assert not re.search(r"\d", pause["text"])
    call.close()
