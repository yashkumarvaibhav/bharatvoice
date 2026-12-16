"""One SIMULATED text pass. Private records, public aggregate. Run from repo root."""

import json
import os
import re
from collections import Counter
from pathlib import Path

from dialogue import budget, cache_writer
from dialogue.llm import Model
from scripts.benchmark import rubrics
from scripts.speech_scores import stats

FILES = {
    "conv": "eval-conv/val/conv-val.jsonl",
    "singles": "eval-v5/val/val-90.jsonl",
    "hard": "eval-hard/val/hard-val-as-conv.jsonl",
}
PRIVATE = budget.PATH.parent / "07f-validation"
OUTPUT = Path("bench/results-07f/validation.json")


def summarize(rows):
    turns = [t for row in rows for t in row["turns"]]
    diagnostics = [d for t in turns for d in t["diagnostics"]]
    writers = [d for d in diagnostics if d["stage"] == "writer"]
    repeated = 0
    for t in turns:
        sentences = [
            s.casefold()
            for s in re.split(r"(?<=[.!?।])\s+|\n+", t["reply"].strip())
            if s
        ]
        repeated += len(sentences) - len(set(sentences))
    return {
        "counts": rubrics.aggregate(rows),
        "turns": len(turns),
        "empty": sum(not t["reply"].strip() for t in turns),
        "duplicates": repeated,
        "ended_without_acceptance": sum(
            any(
                t["kind"] == "acknowledged" and not t.get("accepted")
                for t in row["turns"]
            )
            for row in rows
        ),
        "latency_ms": stats([t["ms"] for t in turns]),
        "writer_turn_ms": stats(
            [
                t["ms"]
                for t in turns
                if any(d["stage"] == "writer" for d in t["diagnostics"])
            ]
        ),
        "attempts": dict(Counter(f"{d['provider']} {d['status']}" for d in writers)),
        "checks": dict(
            Counter(reason for d in diagnostics for reason in d.get("rejections", []))
        ),
        **{
            k: sum(d.get(k, 0) for d in diagnostics)
            for k in ("mismatches", "retries", "drops")
        },
    }


def main():
    if not all(os.getenv(k) for k in ("OPENAI_API_KEY_DEMO", "META_MODEL_API_KEY")):
        raise RuntimeError("Supply demo and fallback credentials")
    os.environ["OPENAI_API_KEY"] = os.environ["OPENAI_API_KEY_DEMO"]
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=False)
    budget.PATH = PRIVATE / "ledger.sqlite3"
    budget.CAPS.update(openai=2_000_000_000, meta=200_000_000)
    cache_writer.LIMIT = 6.8
    model = Model("openai", "live")
    results = {"bank": "SIMULATED", "deadline_seconds": cache_writer.LIMIT}
    all_rows = []
    try:
        for name, filename in FILES.items():
            cases = rubrics.read(Path("../logs") / filename)
            path = PRIVATE / (name + ".jsonl")
            # Exercise LocalCall for singles too so actual delivery, summary
            # and receipt are observable to the existing singles assertions.
            inputs = cases
            if name == "singles":
                inputs = [
                    {
                        "id": case["id"],
                        "language": case["language"],
                        "type": "single",
                        "turns": [{"say": case["question"]}],
                    }
                    for case in cases
                ]
            rubrics.record(path, inputs, model, True)
            rows = rubrics.read(path)
            for case, row in zip(cases, rows, strict=True):
                assert case["id"] == row["id"]
                row["tests"] = rubrics.assertions(case, row, {})
            results[name] = summarize(rows)
            all_rows.extend(rows)
            print(name, results[name], flush=True)
    finally:
        model.close()
        results["total"] = summarize(all_rows)
        with budget.ledger() as db:
            results["nanodollars"] = {
                p: {"settled": s, "reserved": r}
                for p, s, r in db.execute(
                    "SELECT provider,sum(CASE WHEN prompt IS NOT NULL THEN cost ELSE 0 END),sum(CASE WHEN prompt IS NULL THEN cost ELSE 0 END) FROM charges GROUP BY provider"
                )
            }
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_text(json.dumps(results, indent=2) + "\n")
        print(results["total"], results["nanodollars"])


if __name__ == "__main__":
    main()
