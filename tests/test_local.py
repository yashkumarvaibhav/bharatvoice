from uuid import uuid4

import pytest

from app.contracts import result
from bank import writes
from control.local import LocalCall, Stale


def start(caller):
    return LocalCall(caller.control, caller.entry.customer_id, "en")


def prepare(call, caller):
    call.step(call.cursor, "turn", "temporarily block debit card")
    view = call.step(call.cursor, "verify", caller.entry.code)
    assert view["kind"] == "confirm"
    assert (
        not {"signature", "request_id", "customer_id", "call_id", "action"}
        & view.keys()
    )
    return call.cursor


def test_call_isolation_and_correction(caller, db):
    a, b = start(caller), start(caller)
    old = prepare(a, caller)
    assert b.step(b.cursor, "turn", "balance")["kind"] == "verify"
    with pytest.raises(Stale):
        b.step(old, "confirm")
    assert a.step(old, "turn", "Actually the other card")["kind"] == "cancelled"
    with pytest.raises(Stale):
        a.step(old, "confirm")
    assert not db.execute("SELECT 1 FROM pending_action").fetchone()
    assert a.step(a.cursor, "turn", "temporarily block debit card")["kind"] == "confirm"
    latest = a.cursor
    a.close()
    with pytest.raises(Stale):
        a.step(latest, "confirm")
    assert not db.execute("SELECT 1 FROM verified_call").fetchone()
    assert not db.execute("SELECT 1 FROM card_write").fetchone()
    assert b.step(b.cursor, "verify", caller.entry.code)["kind"] == "clarify"


def test_unmatched_results(caller, db, monkeypatch):
    call = start(caller)
    cursor = prepare(call, caller)
    monkeypatch.setattr(
        writes,
        "apply",
        lambda conn, event: result(
            "APPLIED", action=event.action, last4=event.last4, block_state="TEMPORARY"
        ),
    )
    assert call.step(cursor, "confirm")["kind"] != "applied"
    assert not db.execute("SELECT 1 FROM card_write").fetchone()
    monkeypatch.setattr(call.handoff, "_deliver", lambda *_: uuid4())
    assert call.step(call.cursor, "accept")["kind"] == "receipt_pending"
    with pytest.raises(Stale):
        call.step(call.cursor, "turn", "balance")
