"""02d local speech reservations. Integer nanocredits or nanodollars, no content."""

import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from dialogue import budget
from dialogue.budget import Limit

PATH = Path.home() / ".local/state/bharatvoice/02d.sqlite3"
CAPS = {"gnani": 500_000_000_000, "openai": 300_000_000}


@contextmanager
def ledger():
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(PATH, timeout=10)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS speech(
            ticket INTEGER PRIMARY KEY, provider TEXT, stage TEXT,
            units INTEGER, reserved INTEGER, cost INTEGER)""")
        yield db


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
    if provider == "openai" and budget.DEMO_CAPS is not None:
        # The writer and fallback contend for the same atomic USD allowance.
        # Keep the full reservation on cancellation or uncertain usage.
        budget.reserve(provider, stage, cost)
        return None
    with ledger() as db:
        spent = totals(db)
        if any(spent.get(p, 0) >= cap for p, cap in CAPS.items()) or (
            spent.get(provider, 0) + cost > CAPS[provider]
        ):
            raise Limit("02d speech cap")
        return db.execute(
            "INSERT INTO speech(provider,stage,units,reserved,cost) VALUES(?,?,?,?,?)",
            (provider, stage, units, cost, cost),
        ).lastrowid


def finish_asr(ticket, size):
    if ticket is None:  # Full duration retained in the demo ledger.
        return
    # Only successful streams release unused duration.
    with ledger() as db:
        provider, limit = db.execute(
            "SELECT provider,units FROM speech WHERE ticket=? AND stage='asr'",
            (ticket,),
        ).fetchone()
        if not 0 < size <= limit:
            raise Limit("ASR length")
        db.execute(
            "UPDATE speech SET units=?, cost=? WHERE ticket=?",
            (size, price(provider, "asr", size), ticket),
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
