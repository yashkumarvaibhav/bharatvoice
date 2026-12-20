"""Demo and historical reservations in integer nanodollars. Release failed attempts without touching settled usage."""

import os
import re
from contextlib import contextmanager
from pathlib import Path
from time import time_ns

from dialogue.ledger import Ledger, transaction

PATH = Path.home() / ".local/state/bharatvoice/04c.sqlite3"
CAP = 500_000_000
CAPS = {"openai": CAP, "meta": 200_000_000, "bedrock": 100_000_000}
RATES = {"openai": (750, 4500), "meta": (70, 350), "bedrock": (300, 2500)}


class Limit(RuntimeError):
    """Public demo allowance exhausted."""


# Configured only by the hosted entrypoint. Never reset historical ledgers.
DEMO_CAPS = None


def configure_demo(path, daily_cents, total_cents):
    global PATH, DEMO_CAPS
    if not (0 <= daily_cents <= total_cents <= 100_000):
        raise ValueError("Invalid demo caps")
    PATH = path
    DEMO_CAPS = daily_cents * 10_000_000, total_cents * 10_000_000
    with ledger() as db:
        db.execute("SELECT day FROM charges LIMIT 1")


def check_demo(db, provider, cost):
    # BEGIN IMMEDIATE serialises all three stages, including uncertain charges.
    today, total = db.execute("""
        SELECT COALESCE(sum(cost) FILTER (WHERE day=CURRENT_DATE),0),
               COALESCE(sum(cost),0)
        FROM charges
    """).fetchone()
    daily_cap, total_cap = DEMO_CAPS
    if (
        provider not in {"openai", "meta"}
        or cost <= 0
        or today + cost > daily_cap
        or total + cost > total_cap
    ):
        raise Limit


def check_available(cost):
    # Early refusal before admission. Each actual charge still rechecks atomically.
    with ledger() as db:
        check_demo(db, "openai", cost)


def reserve_demo(db, provider, stage, cost):
    check_demo(db, provider, cost)
    return db.execute(
        "INSERT INTO charges(provider,stage,cost) VALUES(?,?,?)",
        (provider, stage, cost),
    ).lastrowid


def _create(db):
    if DEMO_CAPS is not None:
        db.execute("""CREATE TABLE IF NOT EXISTS charges(
            ticket INTEGER PRIMARY KEY, day TEXT NOT NULL DEFAULT CURRENT_DATE,
            provider TEXT, stage TEXT, cost INTEGER, prompt INTEGER, completion INTEGER)""")
    else:
        db.execute("""CREATE TABLE IF NOT EXISTS charges(
            provider TEXT, stage TEXT, cost INTEGER, prompt INTEGER, completion INTEGER)""")


def _restore(db, spend):
    # Keep old in-flight tickets from releasing or settling new reservations.
    ticket = time_ns()
    if DEMO_CAPS is not None:
        today = db.execute("SELECT CURRENT_DATE").fetchone()[0]
        for day, cost in (spend or {today: DEMO_CAPS[0] // 2}).items():
            db.execute(
                """INSERT INTO charges(ticket,day,provider,stage,cost,prompt,completion)
                   VALUES(?,?,'shared','recovery',?,0,0)""",
                (ticket, day, cost),
            )
            ticket += 1
    else:
        for provider, cap in CAPS.items():
            cost = spend.get(provider, 0) if spend else cap // 2
            db.execute(
                "INSERT INTO charges(rowid,provider,stage,cost,prompt,completion) VALUES(?,?,'recovery',?,0,0)",
                (ticket, provider, cost),
            )
            ticket += 1


def database():
    return Ledger(
        PATH,
        "charges",
        "day" if DEMO_CAPS is not None else "provider",
        _create,
        _restore,
    )


def ledger():
    return transaction(database())


def reserve(provider, stage, cost, *, limit=None):
    if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        raise RuntimeError("Cloud disabled in CI")
    if provider not in RATES or type(cost) is not int or cost < 0:
        raise ValueError("Invalid reservation")
    with ledger() as db:
        if DEMO_CAPS is not None:
            return reserve_demo(db, provider, stage, cost)
        total, turns, attempts = db.execute(
            "SELECT sum(cost),count(*),sum(stage=?) FROM charges WHERE provider=?",
            (stage, provider),
        ).fetchone()
        ceiling = CAPS[provider]
        if stage == "asr" and PATH.name == "04d.sqlite3":
            limit = 15
        if stage == "comparison":
            ceiling -= 140_000_000
        if provider == "bedrock" and (stage != "smoke" or turns):
            raise RuntimeError("One Bedrock smoke only")
        if (
            (total or 0) + cost > ceiling
            or turns >= 850
            or (limit and (attempts or 0) >= limit)
        ):
            raise RuntimeError("04c cap exhausted")
        return db.execute(
            "INSERT INTO charges VALUES(?,?,?,NULL,NULL)", (provider, stage, cost)
        ).lastrowid


def release(ticket):
    """Keep attempt IDs stable and never reverse a settled charge."""
    if ticket is None:
        return False
    with ledger() as db:
        return (
            db.execute(
                "UPDATE charges SET cost=0,prompt=0,completion=0 WHERE rowid=? AND prompt IS NULL",
                (ticket,),
            ).rowcount
            == 1
        )


def error_code(exc):
    """Return only a short machine code, never the provider response or message."""
    response = getattr(exc, "response", None)
    error = getattr(exc, "provider_error", None)
    if response is not None:
        try:
            error = response.json().get("error")
        except (ValueError, TypeError, AttributeError, RuntimeError):
            pass
    if isinstance(error, dict):
        for value in (error.get("code"), error.get("type")):
            if (
                re.fullmatch(
                    r"[a-z][a-z0-9_.-]{0,63}|[0-9]{1,6}", str(value), re.IGNORECASE
                )
                and value
            ):
                return str(value)
    return (
        f"http_{response.status_code}" if response is not None else type(exc).__name__
    )


@contextmanager
def provider_attempt(ticket, sample=None):
    """Scope failure cleanup to this call, including cancellation."""
    try:
        yield
    except BaseException as exc:
        released = release(ticket)
        if sample is not None:
            sample.update(error_code=error_code(exc), released=released)
        raise


def settle(
    ticket, prompt, completion, *, rates=None, cached=0, cache_rate=75, written=0
):
    if any(type(n) is not int or n < 0 for n in (prompt, completion)) or not prompt:
        raise ValueError("Missing usage")
    with ledger() as db:
        row = db.execute(
            "SELECT provider,cost FROM charges WHERE rowid=? AND prompt IS NULL",
            (ticket,),
        ).fetchone()
        if row is None:
            # A rebuilt ledger retains the bound and has no individual receipt.
            return None
        provider, cost = row
        a, b = rates or RATES[provider]
        if (
            type(cached) is not int
            or not 0 <= cached <= prompt
            or type(written) is not int
            or not 0 <= written <= prompt - cached
            or written
            and (provider != "openai" or a not in {100, 2000})
            or (
                cached
                and (a, cache_rate, b)
                not in {
                    (750, 75, 4500),
                    (2000, 100, 10000),
                    (70, 2, 350),
                    (100, 10, 500),
                }
            )
        ):
            raise ValueError("Invalid cached usage")
        actual = (
            a * (prompt - cached)
            + cache_rate * cached
            + b * completion
            + written * a // 4
        )
        if actual > cost:
            raise RuntimeError("Usage exceeded bound")
        db.execute(
            "UPDATE charges SET cost=?,prompt=?,completion=? WHERE rowid=?",
            (actual, prompt, completion, ticket),
        )

        return actual


def totals():
    with ledger() as db:
        return db.execute("""SELECT provider,stage,count(*),sum(cost),sum(prompt),sum(completion)
            FROM charges GROUP BY provider,stage ORDER BY provider,stage""").fetchall()
