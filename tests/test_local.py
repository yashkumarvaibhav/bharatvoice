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
        lambda conn, event, **kwargs: result(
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


@pytest.mark.parametrize("action", list(writes.TARGETS))
def test_voice_action(action, caller, db):
    key, value = writes.TARGETS[action]
    initial = (
        "TEMPORARY"
        if action == "unblock"
        else "UNBLOCKED"
        if key == "block_state"
        else not value
    )
    db.execute(f"UPDATE card_controls SET {key}=%s", (initial,))
    call = start(caller)
    text = action.replace("_", " ") + " debit card"
    assert call.step(call.cursor, "turn", text)["kind"] == "verify"
    readback = call.step(call.cursor, "verify", caller.entry.code)
    assert readback["kind"] == "confirm" and call.binding.action == action
    assert call.binding.last4 in readback["text"]
    answer = call.step(call.cursor, "confirm")
    assert answer["kind"] == "applied"
    for t in ("repeat that", "what did you do?"):
        assert call.step(call.cursor, "turn", t)["text"] == answer["text"]
    assert db.execute("SELECT action FROM card_write").fetchall() == [(action,)]
    db.execute("DELETE FROM verified_call")
    assert call.step(call.cursor, "turn", "repeat that")["kind"] != "applied"


@pytest.mark.parametrize(
    "turn",
    [
        "Sirf online payments band karo, ATM chalu rehne do",
        "Only disable online payments, keep ATM active",
        "सिर्फ ऑनलाइन भुगतान बंद करें, एटीएम चालू रहने दें",
    ],
)
def test_replacement(caller, db, turn):
    db.execute("UPDATE card_controls SET ecom=true,pos=true,atm=true")
    call = start(caller)
    old = prepare(call, caller)
    binding = call.binding
    assert call.step(old, "cancel")["kind"] == "cancelled"
    assert caller.control.confirm(binding, call.proof).code == "DENIED_CONFIRMATION"
    assert call.step(call.cursor, "turn", turn)["kind"] == "confirm"
    assert call.binding.request_id != binding.request_id
    with pytest.raises(Stale):
        call.step(old, "confirm")
    assert call.step(call.cursor, "confirm")["kind"] == "applied"
    assert db.execute("SELECT action,after_state FROM card_write").fetchall() == [
        (
            "disable_ecom",
            {"ecom": False, "atm": True, "pos": True, "block_state": "UNBLOCKED"},
        )
    ]


def test_scoped_history(caller, monkeypatch):
    import json
    from datetime import date
    from pathlib import Path

    from app.live import spoken_turn
    from bank import reads

    original = reads.read
    seen = []

    def capture(conn, customer, intent, e):
        seen.append((intent, e))
        return original(conn, customer, intent, e)

    monkeypatch.setattr(reads, "read", capture)
    for path, key in [
        ("tests/fixtures/test_cases.jsonl", "text"),
        ("bench/results/openai.jsonl", "hypothesis"),
    ]:
        for row in map(json.loads, Path(path).read_text().splitlines()):
            if not row["id"].startswith("TC6.04"):
                continue
            call = start(caller)
            call.session.today = date(2026, 12, 14)
            assert (
                call.step(call.cursor, "turn", spoken_turn(row[key]))["kind"]
                == "verify"
            )
            assert call.step(call.cursor, "verify", caller.entry.code)["kind"] == "read"
            intent, e = seen[-1]
            assert (intent, e.above, e.start, e.end) == (
                "large_transactions",
                5000,
                date(2026, 12, 8),
                date(2026, 12, 14),
            )
    assert len(seen) == 4
