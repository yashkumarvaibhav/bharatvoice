"""04c reservations in integer nanodollars. Never release an uncertain charge."""

import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

PATH = Path.home() / ".local/state/bharatvoice/04c.sqlite3"
CAP = 500_000_000
CAPS = {"openai": CAP, "bedrock": 100_000_000}
RATES = {"openai": (750, 4500), "bedrock": (300, 2500)}


@contextmanager
def ledger():
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(PATH, timeout=10)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS charges(
            provider TEXT, stage TEXT, cost INTEGER, prompt INTEGER, completion INTEGER)""")
        yield db


def reserve(provider, stage, cost, *, limit=None):
    if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        raise RuntimeError("Cloud disabled in CI")
    if provider not in RATES or type(cost) is not int or cost < 0:
        raise ValueError("Invalid reservation")
    with ledger() as db:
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


def settle(ticket, prompt, completion):
    if any(type(n) is not int or n < 0 for n in (prompt, completion)) or not prompt:
        raise ValueError("Missing usage")
    with ledger() as db:
        provider, cost = db.execute(
            "SELECT provider,cost FROM charges WHERE rowid=? AND prompt IS NULL",
            (ticket,),
        ).fetchone()
        a, b = RATES[provider]
        actual = a * prompt + b * completion
        if actual > cost:
            raise RuntimeError("Usage exceeded bound")
        db.execute(
            "UPDATE charges SET cost=?,prompt=?,completion=? WHERE rowid=?",
            (actual, prompt, completion, ticket),
        )


def totals():
    with ledger() as db:
        return db.execute("""SELECT provider,stage,count(*),sum(cost),sum(prompt),sum(completion)
            FROM charges GROUP BY provider,stage ORDER BY provider,stage""").fetchall()
