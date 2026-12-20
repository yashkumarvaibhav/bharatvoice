"""Typed SIMULATED phone rehearsal. DATABASE_URL points to a local indexed KB.

Run with python -m scripts.video.pretest. Requires CREATEDB and the same local
OpenAI demo credential as the phone. All runs share one six-cent ledger.
"""

import argparse
import json
import os
import re
import secrets
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from app import live
from bank.seed import seed
from control import policy, verifier
from dialogue import budget
from dialogue.personal_speech import day, number
from kb.compact import check_index
from scripts.callers import mobile_for

CUSTOMER = 12
TENURE = "What is the minimum tenure for a fixed deposit?"
GUEST = "9000000001"


@contextmanager
def bank():
    source = os.environ["DATABASE_URL"]
    settings = conninfo_to_dict(source)
    if settings.get("host") not in ("localhost", "127.0.0.1", "::1") or settings.get(
        "hostaddr"
    ) not in (None, "127.0.0.1", "::1"):
        raise ValueError("Use local PostgreSQL on loopback")
    name = "video_" + uuid4().hex
    with psycopg.connect(source, autocommit=True) as kb, TemporaryDirectory() as tmp:
        if kb.info.hostaddr not in ("127.0.0.1", "::1"):
            raise ValueError("Use local PostgreSQL on loopback")
        check_index(kb)
        os.environ["BV_KB_DSN"] = source
        kb.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            os.environ["DATABASE_URL"] = make_conninfo(source, dbname=name)
            with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
                private = Path(tmp) / verifier.DEMO_FILE
                verifier.save_demo(seed(db, previous=private), private)
                yield db, json.loads(private.read_text())[CUSTOMER - 1]
        finally:
            os.environ["DATABASE_URL"] = source
            kb.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


@contextmanager
def phone(key, mobile):
    with ExitStack() as cleanup:
        call = live.open_call(key, policy.lookup_key(mobile))
        cleanup.callback(call.control.conn.close)
        cleanup.callback(call.session.provider.close)
        cleanup.callback(call.close)
        print("Agent [en]", live.WELCOME["en"])
        yield call


def rehearse(db, entry, original):
    key = secrets.token_bytes(32)
    flags = []

    def report(view, expected, lang="en"):
        text = view["text"]
        if entry["code"] in text:
            raise RuntimeError("Unsafe reply suppressed")
        print(f"Agent [{view['language']} {view['kind']}] {text}")
        for src in view["sources"]:
            print(
                "  Source",
                src["id"],
                src["source"],
                src["section"],
                src["page"],
                src["effective_date"],
            )
        if view["kind"] != expected or view["language"] != lang:
            flags.append(
                f"Expected {lang} {expected}, got {view['language']} {view['kind']}"
            )
            print("FLAG", flags[-1])
        if re.search(r"\b(?:PIN|OTP|CVV|password)\b", text, re.IGNORECASE):
            flags.append("Unexpected secret warning")
        if expected == "answer" and not view["sources"]:
            flags.append("Missing product source")
        if view["team"]:
            print("  Support offered", view["team"])
        return view

    def say(line, expected="read", lang="en"):
        print("Caller", line)
        safe = call.offered_choice(line) or live.spoken_turn(line) or "[redacted]"
        return report(call.speech(call.cursor, safe, None), expected, lang)

    print("Video 1 · SIMULATED guest")
    with phone(key, GUEST) as call:
        if call.ids["customer_id"] is not None:
            raise ValueError("Guest number now registered")
        say(TENURE, "answer")
        guest = say("What is my account balance?", "handoff")
        if "call from your registered mobile number" not in guest["text"]:
            flags.append("Missing registered mobile instruction")
        say("Do saal ki FD ka rate kya hai?", "clarify", "hinglish")
        if call.phase == "clarify":
            say(
                "Regular customer ke liye, domestic callable FD, ek lakh rupaye.",
                "clarify",
                "hinglish",
            )
            if call.numbers.pending:
                say("Haan", "answer", "hinglish")
            else:
                flags.append("Unexpected FD clarification")

    print("Video 2 · SIMULATED customer", CUSTOMER)
    with phone(key, mobile_for(db, entry)) as call:
        if str(call.ids["customer_id"]) != entry["customer_id"]:
            raise ValueError("Unexpected caller")
        say(TENURE, "answer")
        say("मेरे बचत खाते में कितना पैसा है?", "verify", "hi")
        if call.phase != "verify":
            raise RuntimeError("No verification prompt")
        print("Keypad · verify")
        report(call.step(call.cursor, "verify", entry["code"]), "clarify", "hi")
        snapshot = policy.admin_records(db, CUSTOMER)
        first = snapshot["savings"][0]
        balance = say("The first one. Can we switch to English?")
        if (
            first["last4"] not in balance["text"]
            or number(first["balance"]) not in balance["text"]
        ):
            flags.append("Balance mismatch")
        # "Last five" resolves to one latest posting. Use a bounded range
        # and compare what was actually read with the viewer's first five.
        if original:
            history = say("Show my last five transactions")
        else:
            say(
                "Show my first account transactions from 1 July to 31 December.",
                "clarify",
            )
            if not call.numbers.pending:
                raise RuntimeError("Expected date readback before saying yes")
            history = say("Yes")
        rows = snapshot["transactions"]
        recent = [r for r in rows if r["slot"] == 1][:5]
        if (
            len(recent) != 5
            or history["text"].count("₹") != 5
            or any(
                f"On {day(row['date'], 'en')}, ₹{number(row['amount'])} was {row['direction'].lower()}ed"
                not in history["text"]
                for row in recent
            )
        ):
            flags.append("Transaction mismatch")
        say("Please temporarily block my debit card", "confirm")
        before = policy.admin_records(db, CUSTOMER)
        if (
            call.phase != "confirm"
            or not call.binding
            or call.binding.action != "temporary_block"
            or call.binding.last4 != before["cards"][0]["last4"]
            or before["cards"][0]["block_state"] != "UNBLOCKED"
            or before["changes"]
        ):
            raise RuntimeError(
                "Unexpected card or readback, stopping before confirmation"
            )
        print("Keypad · confirm")
        report(call.step(call.cursor, "confirm"), "applied")
        loan = snapshot["loan"]
        emi = say("How much is my next loan EMI?")
        if (
            number(loan["emi_amount"]) not in emi["text"]
            or day(loan["due"], "en") not in emi["text"]
        ):
            flags.append("EMI mismatch")
        fd = say("When does my FD mature?")
        if day(snapshot["fd"]["maturity"], "en") not in fd["text"]:
            flags.append("Maturity mismatch")
    after = policy.admin_records(db, CUSTOMER)
    if (
        after["cards"][0]["block_state"] != "TEMPORARY"
        or len(after["changes"]) != 1
        or after["changes"][0]["before"] != "UNBLOCKED"
        or after["changes"][0]["after"] != "TEMPORARY"
    ):
        raise RuntimeError("Unexpected committed records")
    print("Admin after hang-up", after["changes"])
    if flags:
        raise SystemExit("Review flags: " + ", ".join(flags))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--original", action="store_true", help="Recheck the original last-five wording"
    )
    args = parser.parse_args()
    os.environ["DIALOGUE"] = "cascade"
    os.environ.pop("META_MODEL_API_KEY", None)
    budget.configure_demo(budget.PATH.with_name("13b-video.sqlite3"), 6, 6)
    try:
        with bank() as (db, entry):
            rehearse(db, entry, args.original)
    finally:
        print(
            "Cumulative ledger (provider, stage, calls, nanodollars, input, output)",
            budget.totals(),
        )


if __name__ == "__main__":
    main()
