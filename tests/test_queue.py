from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg
import pytest

from control.policy import Control
from control.queue import Handoff, assign, deliver
from dialogue.answers import Reply
from dialogue.session import Session

J4 = "Mere card par ek payment dikha raha hai jo maine nahi kiya"


def ticket(db, call):
    return db.execute(
        "SELECT ticket,receipt,agent FROM transfer WHERE call_id=%s", (call,)
    ).fetchone()


def test_j4_retry_and_claim(db, caller, simulation):
    call = caller.entry.call_id
    q = Handoff(caller.control, call)
    offer = q.observe(Session(None, "hinglish").turn(J4))
    assert offer.queue == "Card Disputes" and not ticket(db, call)
    with db.transaction(), pytest.raises(ValueError):
        q.accept()
    assert q.accept(available=False).kind == "receipt_pending"
    key, receipt, agent = ticket(db, call)
    assert not receipt and not agent and not assign(db, key, uuid4())

    def retry(_):
        with psycopg.connect(simulation[0], autocommit=True) as conn:
            return deliver(Control(conn, caller.control.key), call)

    def claim(agent):
        with psycopg.connect(simulation[0], autocommit=True) as conn:
            return assign(conn, key, agent)

    agents = [uuid4(), uuid4()]
    with ThreadPoolExecutor(2) as pool:
        receipts = list(pool.map(retry, range(2)))
        results = list(pool.map(claim, agents))
    assert sum(results) == 1
    owner = agents[results.index(True)]
    assert receipts[0] == receipts[1] and receipts[0]
    assert ticket(db, call) == (key, receipts[0], owner)
    assert not assign(db, key, agents[results.index(False)], release=True)
    assert assign(db, key, owner) and assign(db, key, owner, release=True)
    assert q.accept().text.startswith("Card Disputes queue ko")
    events = db.execute(
        "SELECT event,detail FROM audit_event WHERE call_id=%s ORDER BY event_id",
        (call,),
    ).fetchall()
    assert [e for e, _ in events] == [
        "dialogue",
        "transfer_offered",
        "transfer_requested",
        "delivery_attempt",
        "error",
        "delivery_attempt",
        "queue_acknowledged",
        "assigned",
        "released",
    ]
    assert db.execute(
        "SELECT language,reason,unresolved,high_friction,attempts FROM journey WHERE call_id=%s",
        (call,),
    ).fetchone() == ("hinglish", "Unrecognised card payment", True, True, 2)


@pytest.mark.parametrize(
    "alias,team",
    [
        ("Card Disputes", "Card Disputes"),
        ("Payment Disputes", "Card Disputes"),
        ("Cards", "Cards"),
        ("Loans", "Loans"),
        ("Fraud", "Fraud"),
        *(
            (name, "General")
            for name in (
                "Customer Support",
                "General",
                "Accounts",
                "Deposits",
                "Payments",
            )
        ),
    ],
)
def test_alias_and_redaction(db, caller, alias, team):
    call = uuid4()
    q = Handoff(caller.control, call)
    assert q.observe(Reply("hi", "handoff", "private 123456789", alias)).queue == team
    assert q.accept(lose_reply=True).kind == "receipt_pending"
    before = ticket(db, call)
    assert (
        before[1] and q.accept().kind == "acknowledged" and ticket(db, call) == before
    )
    assert "private" not in str(
        db.execute(
            "SELECT * FROM audit_event JOIN transfer USING(call_id) WHERE call_id=%s",
            (call,),
        ).fetchall()
    )


def test_isolation(db, verified):
    call = verified.entry.call_id
    pending = verified.prepare()
    q = Handoff(verified.control, call)
    other = Handoff(verified.control, uuid4())
    s = Session(None)
    q.observe(s.turn("fraud"))
    newer = Handoff(verified.control, call)
    newer.observe(s.turn("human agent"))
    with pytest.raises(ValueError):
        q.accept()
    with pytest.raises(ValueError):
        other.accept()
    with pytest.raises(ValueError):
        deliver(verified.control, other.call)
    assert newer.accept().kind == "acknowledged"
    assert verified.confirm(pending).code == "DENIED_CONFIRMATION"
    other.observe(s.turn("huh"))
    other.observe(s.turn("still unsure"))
    other.accept()
    assert db.execute(
        """SELECT reason,verified,clarifications,high_friction FROM journey JOIN transfer USING(call_id)
        WHERE call_id IN (%s,%s) ORDER BY verified""",
        (call, other.call),
    ).fetchall() == [
        ("Repeated confusion", False, 1, True),
        ("Human requested", True, 0, False),
    ]
    for field in ("queue", "language", "kind", "reason"):
        with pytest.raises((ValueError, KeyError)):
            Handoff(verified.control, uuid4()).observe(
                Reply(
                    **(
                        {"language": "hi", "kind": "handoff", "text": ""}
                        | {field: "private"}
                    )
                )
            )


def test_disconnected_store_and_invalid_receipt(simulation, caller, monkeypatch):
    call = uuid4()
    with psycopg.connect(simulation[0], autocommit=True) as conn:
        q = Handoff(Control(conn, caller.control.key), call)
        q.observe(Session(None).turn("agent"))
    assert q.accept().kind == "receipt_pending"
    for invalid in (None, True, "acknowledged"):
        monkeypatch.setattr(q, "_deliver", lambda *args, value=invalid: value)
        assert q.accept().kind == "receipt_pending"


def test_known_outage_and_fraud(caller):
    def offline(request):
        raise TimeoutError

    for phrase, team, reason in [
        ("balance", "General", "Service unavailable"),
        ("fraud", "Fraud", "Suspected fraud"),
        ("I did not make this payment", "Card Disputes", "Disputed payment"),
    ]:
        q = Handoff(caller.control, uuid4())
        assert q.observe(Session(offline).turn(phrase)).queue == team
        assert q.accept().kind == "acknowledged"
        assert q.db.execute(
            "SELECT reason FROM journey WHERE call_id=%s", (q.call,)
        ).fetchone() == (reason,)
