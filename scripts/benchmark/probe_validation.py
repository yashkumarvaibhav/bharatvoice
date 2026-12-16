"""One SIMULATED text pass. Private records, public aggregate. Run from repo root."""

import json
import os
import re
from collections import Counter
from pathlib import Path

from dialogue import budget, cache_writer
from dialogue.llm import Model
from scripts.benchmark import rubrics
from scripts.benchmark.proposals import Tape, as_calls
from scripts.speech_scores import stats

FILES = {
    "conv": "eval-conv/val/conv-val.jsonl",
    "singles": "eval-v5/val/val-90.jsonl",
    "hard": "eval-hard/val/hard-val-as-conv.jsonl",
}
PRIVATE = budget.PATH.parent / "07g-binding"
OUTPUT = Path("bench/results-07g/validation.json")


def closure_metrics(case, row):
    """Count only the first durable receipt. Never count a later closure notice."""
    answerable = closures = unexpected = planner = post = 0
    gaps = set()
    for index, turn in enumerate(row["turns"]):
        if "turns" in case:
            expectations = case["turns"][index]["expect"]
            wanted = any("transfer" in e for e in expectations)
            answer = (
                any("answer" in e or "personal_answer" in e for e in expectations)
                and not wanted
            )
        else:
            answer = (
                case.get("route", "answer" if case["supported"] else "decline_offer")
                == "answer"
            )
        answerable += int(answer)
        if closures:
            post += 1
            continue
        for d in turn["diagnostics"]:
            gaps.update(d.get("writer_gaps", []))
        if turn["kind"] == "acknowledged":
            closures = 1
            unexpected = int(answer)
            planner = int(
                turn.get("transfer_source") not in {"human", "choice", "control"}
                and turn["team"] not in gaps
            )
    return {
        "answerable_turns": answerable,
        "closures": closures,
        "answerable_closures": unexpected,
        "planner_only_transfers": planner,
        "post_closure": post,
    }


def score(case, row):
    row["tests"] = rubrics.assertions(case, row, {})
    row["flow"] = closure_metrics(case, row)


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
        "flow": {k: sum(row["flow"][k] for row in rows) for k in rows[0]["flow"]}
        if rows
        else {},
        "errors": dict(
            Counter(
                f"{d['provider']} {d['error_code']}"
                for d in writers
                if "error_code" in d
            )
        ),
        "released": sum(bool(d.get("released")) for d in writers),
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
        "outcomes": dict(
            Counter(x for d in diagnostics for x in d.get("outcomes", []))
        ),
        "proposals_recorded": sum(
            bool(x) for t in turns for x in t.get("proposals", [])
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


class EvaluationSamples(list):
    """Account for possible remote billing after a local read timeout in this paid run only."""

    def append(self, sample):
        if exposure := sample.get("unreceipted_bound"):
            budget.CAPS[sample["provider"]] -= exposure
        super().append(sample)


def main():
    if os.getenv("BV_EVAL_KEY", "demo") != "demo" or not all(
        os.getenv(k) for k in ("OPENAI_API_KEY_DEMO", "META_MODEL_API_KEY")
    ):
        raise RuntimeError("Supply demo and fallback credentials")

    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=False)
    budget.PATH = PRIVATE / "ledger.sqlite3"
    budget.CAPS.update(openai=2_500_000_000, meta=200_000_000)
    cache_writer.LIMIT = 12.0
    model = Model("openai", "live")
    model.writer_deadline = cache_writer.LIMIT
    model.evaluation_headers = rubrics.development_headers
    model.samples = EvaluationSamples()
    model.tape = Tape()
    results = {"bank": "SIMULATED", "deadline_seconds": cache_writer.LIMIT}
    all_rows = []
    try:
        for name, filename in FILES.items():
            cases = rubrics.read(Path("../logs") / filename)
            path = PRIVATE / (name + ".jsonl")
            # Exercise LocalCall for singles too so actual delivery, summary
            # and receipt are observable to the existing singles assertions.
            inputs = as_calls(cases)
            rubrics.record(path, inputs, model, True)
            rows = rubrics.read(path)
            for case, row in zip(cases, rows, strict=True):
                assert case["id"] == row["id"]
                score(case, row)
            results[name] = summarize(rows)
            all_rows.extend(rows)
            print(name, results[name], flush=True)
    finally:
        model.close()
        results["total"] = summarize(all_rows)
        with budget.ledger() as db:
            results["nanodollars"] = {
                p: {
                    "settled": s,
                    "reserved": r,
                    "unreceipted_bound": sum(
                        d.get("unreceipted_bound", 0)
                        for d in model.samples
                        if d.get("provider") == p
                    ),
                }
                for p, s, r in db.execute(
                    "SELECT provider,sum(CASE WHEN prompt IS NOT NULL THEN cost ELSE 0 END),sum(CASE WHEN prompt IS NULL THEN cost ELSE 0 END) FROM charges GROUP BY provider"
                )
            }
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_text(json.dumps(results, indent=2) + "\n")
        print(results["total"], results["nanodollars"])


if __name__ == "__main__":
    main()
