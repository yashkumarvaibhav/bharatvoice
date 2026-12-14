"""Replay offline synthetic calls into a fresh, dedicated PostgreSQL schema."""

import json
import os
from secrets import token_bytes
from uuid import uuid4

import psycopg

from app.console import timeline
from app.contracts import Confirmation, Keypad, Proposal
from bank.seed import seed
from control.policy import Control
from control.queue import Handoff
from dialogue.session import Session


def replay(conn, demo):
    control = Control(conn, token_bytes(32), fault="timeout_after")
    entry = Keypad(call_id=uuid4(), **demo)
    ids = entry.model_dump(exclude={"code"})
    proof = None
    pending = None

    def submit(request):
        nonlocal pending
        decision = control.propose(Proposal(**ids, **request.model_dump()), proof)
        if decision.code == "CONFIRM_REQUIRED":
            pending = Confirmation(
                **ids,
                **{
                    key: decision.fields[key]
                    for key in ("request_id", "action", "last4")
                },
            )
        return decision

    q = Handoff(control, entry.call_id)
    s = Session(submit)
    q.observe(s.turn("temporarily block debit card"))
    proof = control.keypad(entry).fields["signature"]
    q.observe(s.resume())
    q.observe(s.outcome(control.confirm(pending, proof)))
    q.accept(available=False)
    q.accept()

    def outage(_request):
        raise TimeoutError

    waiting = Handoff(control, uuid4())
    waiting.observe(Session(outage, "en").turn("account balance"))
    waiting.accept(available=False)

    for lang, turns in [
        ("en", ["human agent"]),
        ("hinglish", ["huh", "still unsure"]),
        ("en", ["personal loan processing fee"]),
        ("hi", ["धोखा"]),
        ("hinglish", ["Mere card par ek payment dikha raha hai jo maine nahi kiya"]),
    ]:
        session = Session(None, lang)
        handoff = Handoff(control, uuid4())
        for turn in turns:
            handoff.observe(session.turn(turn))
        handoff.accept()
    return entry.call_id


def export(conn, call):
    return {"queue": "SIMULATED", "call": "D6", "events": timeline(conn, call)}


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        if conn.execute("SELECT to_regclass('audit_event')").fetchone()[0]:
            raise SystemExit("Use a fresh empty demo schema")
        sample = replay(conn, seed(conn)[0])
        print(json.dumps(export(conn, sample), indent=2))
