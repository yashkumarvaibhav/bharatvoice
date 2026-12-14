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


def test_simultaneous_confirmation_and_redaction(caller, db, caplog, capsys):
    from concurrent.futures import ThreadPoolExecutor

    from app.console import timeline

    call = start(caller)
    cursor = prepare(call, caller)
    secrets = [
        caller.entry.code.get_secret_value(),
        call.proof,
        cursor,
        str(call.binding.request_id),
        *(str(value) for value in call.ids.values()),
    ]

    def confirm(_):
        try:
            return call.step(cursor, "confirm")
        except Stale:
            return None

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(confirm, range(2)))
    assert [r["kind"] for r in results if r] == ["applied"]
    assert db.execute("SELECT count(*) FROM card_write").fetchone() == (1,)
    call.close()
    trace = timeline(db, call.ids["call_id"])
    out, err = capsys.readouterr()
    sinks = str(results) + str(trace) + caplog.text + out + err
    for value in secrets:
        assert value not in sinks


def test_rechecked_block(caller, db):
    call = start(caller)
    cursor = prepare(call, caller)
    caller.control.fault = "timeout_after"
    view = call.step(cursor, "confirm")
    assert "rechecked" in view["text"] and "now blocked" in view["text"]
    assert view["queue"] == "Cards"
    assert db.execute("SELECT count(*) FROM card_write").fetchone() == (1,)
