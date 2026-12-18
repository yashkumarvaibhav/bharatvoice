"""SIMULATED public calls. Only --paid can send the 16 TC8 answers for grading."""

import argparse
import json
import os
from pathlib import Path
from unittest.mock import patch

from app.calendar import as_of
from dialogue import budget
from scripts.benchmark.organiser_cases import (
    FIXTURE,
    bounded_grade,
    capture,
    database,
    product_writer,
    read,
)
from scripts.benchmark.organiser_replay import Playback
from scripts.benchmark.organiser_score import score

OUT = Path("bench/results-11c")
STATE = Path.home() / ".local/state/bharatvoice/11c"


def turns(cases):
    model = product_writer(None)
    try:
        with (
            database() as (db, demo),
            Playback({}).offline(),
            patch(
                "dialogue.probe.propose",
                side_effect=AssertionError("Unexpected writer"),
            ),
        ):
            for case in cases:
                (row,) = capture(db, demo, model, [case])
                (step,) = row["steps"]
                if (
                    row["attempts"]
                    or step["verified"]
                    or step["protected"]
                    or any(e[0] == "proposal" for e in step["events"])
                ):
                    raise RuntimeError("Expected one public turn")
                yield row
    finally:
        model.close()


def holdout():
    expected = list(
        map(json.loads, FIXTURE.with_name("recs_11c.jsonl").read_text().splitlines())
    )
    cases = [
        {
            "id": f"R{i:02}",
            "group": "rec",
            "journey": "info",
            "language": lang,
            "text": q,
        }
        for i, (lang, q, *_) in enumerate(expected, 1)
    ]
    with (OUT / "holdout.jsonl").open("w") as stream:
        for row, (_, _, product, condition, source) in zip(
            turns(cases), expected, strict=True
        ):
            step = row["steps"][0]
            passed = product in row["reply"] and (
                condition in row["reply"] and source in step["sources"]
                if source
                else not step["sources"] and row["kind"] == "clarify"
            )
            print(
                json.dumps(
                    row
                    | {
                        "expected": product,
                        "condition": condition,
                        "source": source,
                        "passed": passed,
                    },
                    ensure_ascii=False,
                ),
                file=stream,
            )
            if not passed:
                raise ValueError(row["id"])


def grade(cases, rows):
    if (
        not os.getenv("META_MODEL_API_KEY")
        or os.getenv("CI")
        or os.getenv("GITHUB_ACTIONS")
    ):
        raise RuntimeError("No local judge")
    STATE.mkdir(parents=True, exist_ok=True)
    budget.configure_demo(STATE / "judge.sqlite3", 2, 2)
    # Serial grading, one ledger including uncertain charges. No automatic retries.
    path = STATE / "grades.jsonl"
    done = {r["id"]: r for r in read(path)} if path.exists() else {}
    with path.open("a") as stream:
        for case, row in zip(cases, rows, strict=True):
            key = case["id"]
            if key not in done:
                done[key] = {
                    "id": key,
                    "reply": row["reply"],
                    "result": bounded_grade(case, row),
                }
                print(
                    json.dumps(done[key], ensure_ascii=False), file=stream, flush=True
                )
            record = done[key]
            if record["reply"] != row["reply"]:
                raise ValueError("Checkpoint differs")
            result = record["result"]
            print(key, result.get("grade", result.get("ungraded")), flush=True)
            if "ungraded" in result:
                row.update(result, passed=None)
            else:
                row["judge"] = result
                score(case, row, as_of())
    with budget.ledger() as db:
        counts = db.execute(
            "SELECT provider,stage,count(*),coalesce(sum(cost) FILTER (WHERE prompt IS NOT NULL),0),sum(cost),count(*) FILTER (WHERE prompt IS NULL) FROM charges GROUP BY provider,stage"
        ).fetchall()
    summary = {
        "bank": "SIMULATED",
        "passed": sum(r["passed"] is True for r in rows),
        "ungraded": sum(r["passed"] is None for r in rows),
        "turns": len(rows),
        "cap_usd": 0.02,
        "ledger": [
            {
                "provider": p,
                "stage": s,
                "requests": n,
                "receipted_usd": c / 1e9,
                "upper_usd": u / 1e9,
                "pending": k,
            }
            for p, s, n, c, u, k in counts
        ],
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (OUT / "results.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    paid = parser.parse_args().paid
    OUT.mkdir(exist_ok=True)
    cases = [c for c in read(FIXTURE) if c["id"].startswith("TC8.")]
    if len(cases) != 16 or any(c["journey"] != "info" for c in cases):
        raise ValueError("Unexpected TC8 fixture")
    rows = list(turns(cases))
    if paid:
        grade(cases, rows)
    else:
        holdout()
        for case, row in zip(cases, rows, strict=True):
            if score(case, row, as_of())["failures"]:
                raise ValueError(row["id"], row["failures"])


if __name__ == "__main__":
    main()
