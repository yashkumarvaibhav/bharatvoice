"""Offline SIMULATED replay. Blind-v3 requires an explicit, exclusive final run."""

import argparse
import hashlib
import json
from pathlib import Path

from app.live import spoken_turn
from scripts.compare_04c import Experiment
from scripts.compare_dialogue import read, save
from scripts.eval_v2.data import load
from scripts.eval_v2.replay import database, journey, start

OUT = Path("bench/results-04d")
CASES = Path("bench/eval-v3")


def evaluate(db, demo, name):
    path = CASES / f"{name}.tsv"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if f"{digest}  {path.name}" not in (CASES / "SHA256SUMS").read_text().splitlines():
        raise ValueError("Fixture drift")
    for index, row in enumerate(path.read_text().splitlines(), 1):
        expected, *questions = row.split("\t")
        for language, q in zip(("en", "hi", "hinglish"), questions, strict=True):
            call = start(db, demo, language)
            call.session.cascade = True
            call.session.provider = Experiment(False)
            view = call.step(call.cursor, "turn", spoken_turn(q) or "[redacted]")
            log = db.execute(
                "SELECT event,reason FROM audit_event WHERE call_id=%s ORDER BY event_id",
                (call.ids["call_id"],),
            ).fetchall()
            reasons = [reason for event, reason in log if event == "dialogue"]
            calls = sum(event == "bank_call" for event, _ in log)
            passed = (
                not calls
                and reasons == [expected]
                and view["kind"] == "handoff"
                and view["language"] == language
                and not view["sources"]
                and bool(view["ref"])
                and not any(c.isdigit() for c in view["text"])
            )
            yield {
                "case": index,
                "language": language,
                "expected": expected,
                "audit": reasons,
                "bank_calls": calls,
                "queue": view["queue"],
                "text": view["text"],
                "passed": passed,
            }
            call.close()


def regression(db, demo):
    turns, saved, scripts = load(include_blind=False)
    c = Experiment(False)
    c.arm = "cascade"
    traces = [journey(db, demo, r, capture=c.capture) for r in scripts]
    save(OUT / "journeys.jsonl", traces)
    print("journeys", sum(r["checks"]["complete"] for r in traces), len(traces))
    for engine, h in {"reference": {}, **saved}.items():
        rows = c.cases(db, demo, turns, engine, h)
        baseline = read(Path("bench/results-04c/rules") / f"{engine}.jsonl")
        save(OUT / f"{engine}.jsonl", rows)
        lost = []
        for old, new in zip(baseline, rows, strict=True):
            assert new["id"] == old["id"]
            if old["checks"]["accepted"] and not new["checks"]["accepted"]:
                lost.append(new["id"])
        print(
            engine,
            len(rows),
            sum(r["checks"]["accepted"] for r in rows),
            "lost",
            lost,
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--final-blind-v3", action="store_true")
    final = parser.parse_args().final_blind_v3
    name = "blind-v3" if final else "dev"
    OUT.mkdir(exist_ok=True)
    with database() as (db, demo):
        with (OUT / f"{name}.jsonl").open("x" if final else "w") as f:
            rows = list(evaluate(db, demo, name))
            for r in rows:
                print(json.dumps(r, ensure_ascii=False), file=f)
            print(name, sum(r["passed"] for r in rows), len(rows), flush=True)
        if not final:
            regression(db, demo)
