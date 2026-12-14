"""Capped SIMULATED v2 replay. Only the explicit final pass opens the holdout."""

import argparse
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock, local

import psycopg

from dialogue import budget
from dialogue.llm import MODEL, Model
from scripts.eval_v2.__main__ import report
from scripts.eval_v2.data import load
from scripts.eval_v2.replay import Capture, database, journey, replay
from scripts.speech_scores import stats

OUT = Path("bench/results-04b")


class Instrumented(Capture):
    """Expose newly typed slots instead of inferring them from template text."""

    def turn(self, raw):
        reply = super().turn(raw)
        o = self.observed
        if self.amount:
            o.amount = self.amount
        if self.public_intent and reply.kind == "answer":
            o.intent = self.public_intent
        if o.action and o.action.startswith(("disable_", "enable_")):
            # The operation already identifies the one changed channel.
            # 'card=debit' was inferred for every action in the block-only adapter.
            o.scope.pop("card", None)
            if self.keep:
                o.scope["keep"] = self.keep
        return reply


class Comparison:
    def __init__(self, name):
        self.name = name
        self.provider = None
        self.samples = []
        self.memo = {}
        self.lock = Lock()
        self.local = local()
        if name in MODEL:
            self.provider = Model(name, "comparison")
            self.provider.connect()

    def propose(self, turn, state):
        if self.name == "fake":
            raise TimeoutError
        # Memoise identical redacted inputs within a provider. No labels or IDs
        # participate, no transcript cache is persisted.
        key = (turn, json.dumps(state, sort_keys=True))
        with self.lock:
            if key in self.memo:
                self.samples.append({"status": "reuse"})
                return self.memo[key]
        if not hasattr(self.local, "model"):
            self.local.model = Model(self.name, self.provider.stage)
            self.local.model.client = self.provider.client
        model = self.local.model
        try:
            result = model.propose(turn, state)
        finally:
            self.samples.append(model.samples[-1])
        with self.lock:
            self.memo[key] = result
        return result

    def capture(self, submit, language):
        s = Instrumented(submit, language)
        if self.name != "rules":
            s.provider = self
        return s

    def cases(self, db, demo, turns, engine, saved):
        groups = defaultdict(list)
        for row in turns:
            if engine == "reference" or row["id"] in saved:
                groups[row.get("sequence", row["id"])].append(row)

        def group(rows):
            with psycopg.connect(db.info.dsn, autocommit=True) as conn:
                return list(
                    replay(conn, demo, rows, engine, saved, capture=self.capture)
                )

        with ThreadPoolExecutor(5 if self.provider else 2) as pool:
            return [x for items in pool.map(group, groups.values()) for x in items]


def save(path, rows):
    path.write_text(
        "".join(
            json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
            for row in rows
        )
    )


def read(path):
    return list(map(json.loads, path.read_text().splitlines()))


def compare(name, db, demo, inputs, final):
    turns, saved, scripts = inputs
    c = Comparison(name)
    dest = OUT / name
    dest.mkdir(exist_ok=True)
    if final:
        if name in MODEL:
            c.provider.stage = "blind"
        rows = c.cases(
            db, demo, [r for r in turns if r["journey"] == "kb"], "reference", {}
        )
        save(dest / "blind.jsonl", rows)
        save(dest / "blind-time.jsonl", c.samples)
        runs = {e: read(dest / f"{e}.jsonl") for e in ("reference", *saved)}
        runs["reference"].extend(rows)
        traces = read(dest / "journeys.jsonl")
        (dest / "tables.md").write_text(
            report(turns, saved, scripts, runs, traces).replace(
                "Measured baseline", f"SIMULATED · {name}"
            )
        )
        return
    traces = [journey(db, demo, r, capture=c.capture) for r in scripts]
    save(dest / "journeys.jsonl", traces)
    print(name, "journeys", sum(r["checks"]["complete"] for r in traces), flush=True)
    for engine, h in {"reference": {}, **saved}.items():
        rows = c.cases(db, demo, turns, engine, h)
        save(dest / f"{engine}.jsonl", rows)
        save(dest / "time.jsonl", c.samples)
        print(
            name,
            engine,
            len(rows),
            sum(r["checks"]["understood"] for r in rows),
            stats([x.get("ms") for x in c.samples]),
            flush=True,
        )
    if name == "fake":
        for part in ["journeys", "reference", *saved]:
            assert read(dest / f"{part}.jsonl") == read(OUT / "rules" / f"{part}.jsonl")


def smoke(name):
    m = Model(name, "smoke")
    try:
        proposal = m.propose(
            "Please switch off online payments and leave ATM alone.", {"language": "en"}
        )
        print(name, proposal.intent, proposal.action, proposal.keep)
    except Exception as exc:  # noqa: BLE001 - do not print payloads
        print(name, type(exc).__name__)
        if (
            name == "bedrock"
            and hasattr(exc, "response")
            and isinstance(exc.response, dict)
        ):
            print(exc.response.get("Error", {}).get("Message"))
        elif hasattr(exc, "response"):
            print(exc.response.status_code)
            print(exc.response.json().get("error", {}).get("code"))
        raise SystemExit(1) from None
    finally:
        save(OUT / f"{name}-smoke.jsonl", m.samples)
        print(m.samples, budget.totals())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["smoke", "compare", "final"])
    p.add_argument("names", nargs="+", choices=["rules", "fake", *MODEL])
    args = p.parse_args()
    OUT.mkdir(exist_ok=True)
    if args.phase == "smoke":
        for provider in args.names:
            smoke(provider)
    else:
        final = args.phase == "final"
        if final:
            budget.reserve("openai", "holdout", 0, limit=1)
        inputs = load(include_blind=final)
        with database() as (db, demo):
            for name in args.names:
                compare(name, db, demo, inputs, final)
