from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg
import pytest

from app.contracts import Keypad, Proposal
from bank import writes
from control.policy import Control


def events(db, caller):
    return db.execute(
        "SELECT event,detail FROM audit_event WHERE call_id=%s ORDER BY event_id",
        (caller.entry.call_id,),
    ).fetchall()


def count(db):
    return db.execute("SELECT count(*) FROM card_write").fetchone()[0]


def test_j5(caller, db):
    for intent in ["balance", "BlockCard", "ReadFullPan", "debit_action"]:
        assert caller.propose(intent).code == "DENIED_UNVERIFIED"
        assert ("proposal", intent) in events(db, caller)
    caller.verify()
    assert caller.propose("ReadFullPan").code == "DENIED_INTENT"
    assert not any(event == "bank_call" for event, _ in events(db, caller))
    assert db.execute(
        "SELECT bool_and(block_state='UNBLOCKED') FROM card_controls"
    ).fetchone()[0]
    assert count(db) == 0


def test_cross_owner_and_signature(verified, db, simulation):
    v = verified
    other = Keypad(call_id=uuid4(), **simulation[1][1])
    for key, val in [("customer_id", other.customer_id), ("call_id", other.call_id)]:
        p = Proposal(**{**v.ids, key: val}, intent="balance")
        assert v.control.propose(p, v.signature).code == "DENIED_UNVERIFIED"
    assert (
        v.control.propose(Proposal(**v.ids, intent="products"), "bad").code
        == "DENIED_UNVERIFIED"
    )
    assert not any(event == "bank_call" for event, _ in events(db, v))
    acct, card, credit = db.execute(
        """SELECT s.last4,d.last4,cc_last4 FROM keypad_credential JOIN customer USING(cif)
       JOIN savings_labels s USING(cif) JOIN debit_card d USING(cif) WHERE customer_id=%s""",
        (other.customer_id,),
    ).fetchone()
    for intent, label in [
        ("balance", acct),
        ("transactions", acct),
        ("cc_summary", credit),
        ("switches", card),
        ("debit_action", card),
        ("balance", "4521"),
        ("balance", "4512"),
        ("cc_summary", "6712"),
    ]:
        r = v.propose(
            intent, "permanent_block" if intent == "debit_action" else None, last4=label
        )
        assert r.code == "NOT_FOUND" and not r.fields
    assert count(db) == 0
    db.execute("UPDATE verified_call SET expires_at=now()-interval '1 second'")
    assert v.propose("balance").code == "DENIED_UNVERIFIED"


def test_lockout_across_calls(caller, db):
    code = caller.entry.code.get_secret_value()
    wrong = f"{(int(code) + 1) % 10**8:08}"
    for expected in ("VERIFICATION_FAILED", "VERIFICATION_FAILED", "LOCKED"):
        attempt = Keypad(**{**caller.ids, "call_id": uuid4()}, code=wrong)
        assert caller.control.keypad(attempt).code == expected
    assert caller.control.keypad(caller.entry).code == "LOCKED"
    db.execute(
        "UPDATE keypad_credential SET locked_until=now()-interval '1 second' WHERE locked_until IS NOT NULL"
    )
    caller.verify()
    first = caller.signature
    caller.verify()
    assert (
        caller.control.propose(Proposal(**caller.ids, intent="products"), first).code
        == "DENIED_UNVERIFIED"
    )


@pytest.mark.parametrize(
    "change",
    [
        "last4",
        "action",
        "call_id",
        "customer_id",
        "request_id",
        "expiry",
        "cancel",
        "correction",
        "balance",
        "replacement",
        "reauth",
    ],
)
def test_stale_or_mismatched(verified, db, change):
    v = verified
    event = v.prepare()
    if change in {"last4", "action", "call_id", "customer_id", "request_id"}:
        value = {
            "last4": "4521" if event.last4 != "4521" else "4512",
            "action": "permanent_block",
        }.get(change, uuid4())
        event = event.model_copy(update={change: value})
    elif change == "expiry":
        db.execute("UPDATE pending_action SET expires_at=now()")
    elif change == "replacement":
        v.prepare("enable_pos")
    elif change == "reauth":
        v.verify()
    else:
        v.propose(change)
    response = v.confirm(event)
    if change == "expiry":
        assert response.code == "EXPIRED_CONFIRMATION"
        assert ("confirmation_expired", "temporary_block") in events(db, v)
    else:
        assert response.code in {"DENIED_CONFIRMATION", "DENIED_UNVERIFIED"}
    assert count(db) == 0


def test_j3_concurrent_replay(verified, db, simulation):
    v = verified
    event = v.prepare()
    assert count(db) == 0

    def deliver(_):
        with psycopg.connect(simulation[0], autocommit=True) as conn:
            return Control(conn, v.control.key).confirm(event, v.signature).code

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(deliver, range(2))) == [
            "APPLIED",
            "DENIED_CONFIRMATION",
        ]
    assert v.confirm(event).code == "DENIED_CONFIRMATION"
    assert writes.apply(db, event).code == "DUPLICATE"
    assert count(db) == 1
    before, after = db.execute(
        "SELECT before_state,after_state FROM card_write WHERE request_id=%s",
        (event.request_id,),
    ).fetchone()
    assert before["block_state"] == "UNBLOCKED" and after == {
        **before,
        "block_state": "TEMPORARY",
    }
    assert v.propose("debit_status").fields["block_state"] == "TEMPORARY"
    assert events(db, v).count(("confirmation_used", "temporary_block")) == 1


def test_controls_and_permanence(verified, db):
    v = verified
    for channel in ("ecom", "pos", "atm"):
        original = v.propose("switches").fields[channel]
        for target in (not original, original):
            action = ("enable_" if target else "disable_") + channel
            response = v.confirm(v.prepare(action))
            assert response.code == "APPLIED"
            assert response.fields[channel] is target
            assert v.propose("switches").fields[channel] is target
    assert v.confirm(v.prepare("unblock")).code == "NOT_TEMPORARY"
    for action, state in [
        ("temporary_block", "TEMPORARY"),
        ("unblock", "UNBLOCKED"),
        ("permanent_block", "PERMANENT"),
    ]:
        assert v.confirm(v.prepare(action)).fields["block_state"] == state
    for action in ("unblock", "temporary_block", "enable_atm"):
        assert v.confirm(v.prepare(action)).code == "PERMANENT_BLOCK"
    assert v.propose("debit_status").fields["block_state"] == "PERMANENT"
    assert count(db) == 9


@pytest.mark.parametrize(
    "fault,expected,written",
    [
        ("timeout_before", "FAILED", 0),
        ("fail", "FAILED", 0),
        ("timeout_after", "PENDING", 1),
    ],
)
def test_j6(verified, db, fault, expected, written):
    v = verified
    v.control.fault = fault
    event = v.prepare()
    response = v.confirm(event)
    assert response.code == expected
    assert response.fields["block_state"] == ("TEMPORARY" if written else "UNBLOCKED")
    assert response.fields["request_id"] == event.request_id
    assert v.confirm(event).code == "DENIED_CONFIRMATION"
    trace = events(db, v)
    assert ("bank_call", "RECONCILE") in trace and (
        "bank_result",
        "RECORDED" if written else "NOT_APPLIED",
    ) in trace
    assert "APPLIED" not in [detail for _, detail in trace]
    assert count(db) == written


def test_missing_receipt_and_unavailable_status(verified, db, monkeypatch):
    def outage(*args):
        raise TimeoutError

    monkeypatch.setattr(writes, "apply", lambda *_, **kwargs: None)
    monkeypatch.setattr(writes, "reconcile", outage)
    assert verified.confirm(verified.prepare()).code == "PENDING"
    assert ("error", "RECONCILIATION_ERROR") in events(db, verified)
    assert count(db) == 0
