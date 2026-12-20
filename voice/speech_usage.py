"""02d local speech reservations. Integer nanocredits or nanodollars, no content."""

import os
import sqlite3
from contextvars import ContextVar
from pathlib import Path
from time import time_ns

from dialogue import budget
from dialogue.budget import Limit
from dialogue.ledger import Ledger, transaction

PATH = Path.home() / ".local/state/bharatvoice/02d.sqlite3"
CAPS = {"gnani": 500_000_000_000, "openai": 300_000_000}

# Optional persistent sublimit inside the shared speech ledger.
allowance = ContextVar("speech_allowance", default=None)


def _create(db):
    db.execute("""CREATE TABLE IF NOT EXISTS speech(
        ticket INTEGER PRIMARY KEY, provider TEXT, stage TEXT,
        units INTEGER, reserved INTEGER, cost INTEGER)""")
    columns = {row[1] for row in db.execute("PRAGMA table_info(speech)")}
    for name in ("scope TEXT", "status TEXT", "demo_ticket INTEGER"):
        if name.split()[0] not in columns:
            db.execute(f"ALTER TABLE speech ADD COLUMN {name}")


def _restore(db, spend):
    ticket = time_ns()
    for provider, cap in CAPS.items():
        cost = spend.get(provider, 0) if spend else cap // 2
        db.execute(
            """INSERT INTO speech(ticket,provider,stage,units,reserved,cost,status)
               VALUES(?,?,'recovery',0,?,?,'retained')""",
            (ticket, provider, cost, cost),
        )
        ticket += 1


def ledger(shared=False):
    speech = Ledger(PATH, "speech", "provider", _create, _restore)
    return transaction(speech, budget.database() if shared else None)


def totals(db):
    return dict(db.execute("SELECT provider, sum(cost) FROM speech GROUP BY provider"))


def price(provider, stage, units):
    if stage == "asr":
        # 16 kHz PCM16 bytes, including padding. Round up to a nanounit.
        rate = 20_000_000_000 if provider == "gnani" else 17_000_000 * 60
        return (rate * units + 115_200_000 - 1) // 115_200_000
    if provider == "gnani":
        return units * 1_800_000
    # Mini TTS has no usage field. Reserve generously for short utterances
    # (at least 36 audio seconds plus prompt), keep even on cancellation.
    return max(10_000_000, units * 100_000)


def reserve(provider, stage, units):
    if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        raise RuntimeError("Speech disabled in CI")
    if stage not in ("asr", "tts") or type(units) is not int or units <= 0:
        raise ValueError("Invalid speech reservation")
    cost = price(provider, stage, units)
    shared = provider == "openai" and budget.DEMO_CAPS is not None
    with ledger(shared) as db:
        spent = totals(db)
        if any(spent.get(p, 0) >= cap for p, cap in CAPS.items()) or (
            spent.get(provider, 0) + cost > CAPS[provider]
        ):
            raise Limit("02d speech cap")
        scope = None
        if allowance.get():
            scope, credits = allowance.get()
            if provider == "gnani":
                used = db.execute(
                    "SELECT coalesce(sum(cost),0) FROM speech WHERE (scope=? OR stage='recovery') AND provider='gnani'",
                    (scope,),
                ).fetchone()[0]
                if used + cost > credits:
                    raise Limit("Gnani allowance")
        demo = budget.reserve_demo(db, provider, stage, cost) if shared else None
        # On timeout, cancellation or process loss retain the entire bound.
        ticket = db.execute(
            """INSERT INTO speech(provider,stage,units,reserved,cost,scope,status,demo_ticket)
               VALUES(?,?,?,?,?,?,'retained',?)""",
            (provider, stage, units, cost, cost, scope, demo),
        ).lastrowid
        return ticket, demo


def finish_asr(reservation, size):
    ticket, demo = reservation
    with ledger(demo is not None) as db:
        row = db.execute(
            "SELECT provider,units FROM speech WHERE ticket=? AND stage='asr'",
            (ticket,),
        ).fetchone()
        if row is None:
            # Recovery retained the reservation in aggregate.
            return
        provider, limit = row
        if not 0 < size <= limit:
            raise Limit("ASR length")
        cost = price(provider, "asr", size)
        db.execute(
            "UPDATE speech SET units=?,cost=?,status='settled' WHERE ticket=?",
            (size, cost, ticket),
        )
        if demo is not None:
            db.execute("UPDATE demo.charges SET cost=? WHERE ticket=?", (cost, demo))


def finish_tts(reservation):
    # Gnani charges per input character. Mini supplies no token receipt, so
    # keep its conservative bound even after complete playback.
    ticket, _ = reservation
    with ledger() as db:
        db.execute(
            "UPDATE speech SET status='settled' WHERE ticket=? AND stage='tts'",
            (ticket,),
        )


def usage():
    with ledger() as db:
        db.row_factory = sqlite3.Row
        return {
            "nano_totals": totals(db),
            "calls": [
                dict(row) for row in db.execute("SELECT * FROM speech ORDER BY ticket")
            ],
        }
