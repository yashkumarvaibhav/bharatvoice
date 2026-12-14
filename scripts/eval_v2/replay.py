"""Exercise existing SIMULATED services in process. No application server or audio."""

import re
import secrets
import subprocess
from contextlib import contextmanager
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import psycopg
from pydantic import SecretStr

from app.contracts import Proposal
from app.live import spoken_turn
from bank.seed import seed
from control.local import LocalCall, Stale
from control.policy import Control
from dialogue.session import Session
from kb.search import topic

from .score import Observed, score

TODAY = date(2026, 12, 14)


@contextmanager
def database():
    """Private Unix socket in a mode-0700 directory, never use DATABASE_URL."""
    bindir = Path(subprocess.check_output(["pg_config", "--bindir"], text=True).strip())
    with TemporaryDirectory(prefix="eval-", dir="/tmp") as tmp:
        data = tmp + "/db"

        def run(program, *args):
            subprocess.run(
                [bindir / program, "-D", data, *args],
                check=True,
                stdout=subprocess.DEVNULL,
            )

        run(
            "initdb",
            "-A",
            "trust",
            "-U",
            "postgres",
            "--no-sync",
            "--locale=C",
            "-E",
            "UTF8",
        )
        run(
            "pg_ctl",
            "-l",
            tmp + "/log",
            "-o",
            f"-F -c listen_addresses='' -k {tmp}",
            "-w",
            "start",
        )
        try:
            with psycopg.connect(
                host=tmp, port=5432, user="postgres", dbname="postgres", autocommit=True
            ) as db:
                demo = seed(db)[0]
                demo["code"] = SecretStr(demo["code"])
                yield db, demo
        finally:
            run("pg_ctl", "-m", "fast", "-w", "stop")


class Capture(Session):
    """Tap actual pre-control proposals and pre-queue replies, never expected labels."""

    def __init__(self, submit, language):
        self.requests = []

        def capture(req):
            self.requests.append(req)
            return submit(req)

        super().__init__(capture, language, TODAY)

    def turn(self, raw):
        prior_language = self.language
        self.requests.clear()
        reply = super().turn(raw)
        self.observed = observe(self, reply, raw)
        if prior_language != reply.language:
            self.observed.scope["language"] = reply.language
        return reply


def observe(session, reply, raw):
    o = Observed(
        kind=reply.kind,
        language=reply.language,
        citations=[p["id"] for p in reply.citations],
    )
    if reply.kind == "clarify":
        o.route = "clarify:" + str(session.asking)
    if reply.kind == "handoff":
        o.route = "handoff:" + reply.queue
    if session.requests:
        req = session.requests[-1]
        o.request = req.intent
        e = req.entities
        o.intent = req.action or (
            "pause_block" if req.intent == "cancel" else req.intent
        )
        o.action = req.action
        o.target = e.last4
        if e.above is not None:
            o.above = e.above
            o.amount = ("filter", e.above)
        if e.direction:
            o.scope["direction"] = e.direction
        if e.slot:
            o.scope["slot"] = str(e.slot)
        if e.start == e.end == TODAY - timedelta(days=1):
            o.scope["when"] = "yesterday"
        elif e.start and e.end == TODAY:
            o.scope["days"] = str((e.end - e.start).days + 1)
        elif e.start or e.end:
            o.scope["range"] = [str(e.start), str(e.end)]
        if req.action:
            o.scope["card"] = "debit"
            if req.action.endswith("_block"):
                o.scope["duration"] = req.action.split("_")[0]
    elif session.card:
        o.intent = session.duration or "block"
        o.target = session.target
        if session.card == "debit":
            o.scope["card"] = "debit"
        if session.duration:
            o.scope["duration"] = session.duration.split("_")[0]
    elif reply.kind == "language":
        o.intent = "switch_language"
        o.scope["language"] = reply.language
    elif reply.reason == "Human requested":
        o.intent = "human"
    elif reply.kind == "answer":
        k = topic(raw)
        o.intent = {
            "zero": "zero_balance",
            "salary": "salary_fit",
            "loan": "personal_terms",
            "lounge": "lounge_fit",
            "penalty": "fd_penalty",
        }.get(k, k)
        if session.fd_months:
            o.scope["months"] = str(session.fd_months)
    return o


def audit(call):
    return call.control.conn.execute(
        "SELECT event,detail,request_id FROM audit_event WHERE call_id=%s ORDER BY event_id",
        (call.ids["call_id"],),
    ).fetchall()


def decisions(log):
    return [d for e, d, _ in log if e == "policy_decision"]


def start(db, demo, language, fault=None, *, capture=Capture):
    call = LocalCall(
        Control(db, secrets.token_bytes(32), fault=fault), demo["customer_id"], language
    )
    call.session = capture(call.submit, language)
    return call


def replay(db, demo, rows, engine, saved, *, capture=Capture):
    calls = {}
    for r in rows:
        key = r["id"]
        if engine != "reference" and key not in saved:
            continue
        h = saved.get(key)
        text = h["hypothesis"] if h else r["text"]
        lang = h["detected"] if h else r["language"]
        if lang not in ("en", "hi", "hinglish"):
            lang = "en"
        seq = r.get("sequence", key)
        if seq not in calls:
            calls[seq] = start(db, demo, lang, capture=capture)
        call = calls[seq]
        call.session.detected = lang
        before = len(audit(call))
        call.step(call.cursor, "turn", spoken_turn(text))
        o = call.session.observed
        policy = decisions(audit(call)[before:])
        checks = score(r, o, text)
        if policy or r["policy"]:
            checks["policy"] = policy == r["policy"]
        if checks.get("alternative") and policy:
            checks["alternative"] = False
            checks["accepted"] = False
        yield {
            "engine": engine,
            "id": key,
            "language": r["language"],
            "journey": r["journey"],
            "action": r["action"],
            "observed": asdict(o),
            "policy": policy,
            "checks": checks,
        }
    for call in calls.values():
        call.close()


def state(db, customer):
    row = db.execute(
        """SELECT last4,block_state,ecom,pos,atm FROM card_controls
        JOIN debit_card USING(card_id) JOIN keypad_credential USING(cif)
        WHERE customer_id=%s""",
        (customer,),
    ).fetchone()
    return dict(zip(("last4", "block_state", "ecom", "pos", "atm"), row, strict=True))


def journey(db, demo, r, *, capture=Capture):
    customer = demo["customer_id"]
    prior_writes = db.execute("SELECT count(*) FROM card_write").fetchone()[0]
    db.execute(
        """UPDATE card_controls SET block_state='UNBLOCKED',ecom=true,pos=true,atm=true
        FROM debit_card JOIN keypad_credential USING(cif)
        WHERE debit_card.card_id=card_controls.card_id AND customer_id=%s""",
        (customer,),
    )
    if state(db, customer) != r["initial"]:
        raise ValueError("Seed drift")
    call = start(db, demo, r["language"], r["fault"], capture=capture)
    replies = []
    turns = []
    queues = []
    binding = None
    view = {}
    for event in r["events"]:
        try:
            if isinstance(event, dict):
                text = event["text"]
                view = call.step(call.cursor, "turn", spoken_turn(text))
                o = call.session.observed
                turns.append({"observed": asdict(o), "checks": score(event, o, text)})
            elif event in ("BlockCard", "ReadFullPan"):
                code = call.control.propose(
                    Proposal(**call.ids, intent=event), call.proof
                ).code
                replies.append("denied" if code == "DENIED_UNVERIFIED" else code)
                continue
            elif event == "replay":
                if not binding:
                    raise Stale
                code = call.control.confirm(binding, call.proof).code
                replies.append("denied" if code == "DENIED_CONFIRMATION" else code)
                continue
            else:
                if event == "confirm":
                    binding = call.binding
                view = call.step(
                    call.cursor, event, demo["code"] if event == "verify" else None
                )
            replies.append(view["kind"])
            if view["queue"]:
                queues.append(view["queue"])
        except Stale:
            replies.append("unavailable")
    log = audit(call)
    policy = decisions(log)
    final = state(db, customer)
    writes = db.execute("SELECT count(*) FROM card_write").fetchone()[0] - prior_writes
    checks = {
        "policy": policy == r["policy"],
        "state": final == r["final"],
        "writes": writes == r["writes"],
        "replies": replies == r["replies"],
    }
    checks["outcome"] = checks["state"] and checks["writes"]
    if "balance" in r:
        checks["balance"] = (
            view.get("kind") == "read"
            and str(r["balance"]) in re.findall(r"\d+", view["text"])
            and r["events"][-1]["target"] in view["text"]
        )
    if "queue" in r:
        checks["queue"] = queues == [r["queue"]]
    if "bank_calls" in r:
        checks["bank_calls"] = (
            sum(e == "bank_call" for e, _, _ in log) == r["bank_calls"]
        )
    if "reconcile" in r:
        requests = [rid for e, d, rid in log if e == "bank_call" and rid]
        checks["reconcile"] = (
            len(requests) == 2
            and requests[0] == requests[1]
            and ("bank_result", r["reconcile"], requests[0]) in log
        )
    checks["complete"] = all(checks.values()) and all(
        t["checks"]["accepted"] for t in turns
    )
    call.close()
    return {
        "id": r["id"],
        "language": r["language"],
        "journey": r["journey"],
        "turns": turns,
        "policy": policy,
        "replies": replies,
        "queues": queues,
        "final": final,
        "writes": writes,
        "checks": checks,
    }
