"""Aggregate private SIMULATED receipts without saving any caller or model text."""

import json
from collections import Counter
from pathlib import Path

from scripts.benchmark import probe_validation as validation
from scripts.benchmark import rubrics
from scripts.speech_scores import stats


def summary(rows):
    turns = [t for r in rows for t in r["turns"]]
    writers = [d for t in turns for d in t["diagnostics"] if d["stage"] == "writer"]
    checked = [d for t in turns for d in t["diagnostics"] if d["stage"] == "grounding"]
    coverage = {}
    for provider in ("openai", "meta"):
        samples = [d for d in writers if d["provider"] == provider]
        usage = [d for d in samples if d.get("prompt")]
        coverage[provider] = {
            "attempts": len(samples),
            "received_usage": len(usage),
            "zero_cached_tokens": sum(d.get("cached", 0) == 0 for d in usage),
            "cached_tokens": sum(d.get("cached", 0) for d in usage),
            "prompt_tokens": sum(d["prompt"] for d in usage),
            "output_tokens": sum(d["completion"] for d in usage),
            "attempt_ms": stats([d["ms"] for d in samples]),
        }
    return {
        "providers": coverage,
        "turns_with_parsed_proposal": sum(
            any(
                d.get("stage") == "writer" and d.get("status") == "ok"
                for d in t["diagnostics"]
            )
            for t in turns
        ),
        "turns_with_retained_proposal": sum(any(t.get("proposals", [])) for t in turns),
        "suppressed_attempts": sum(
            v is None for t in turns for v in t.get("proposals", [])
        ),
        "blocked_after_parse": sum(
            d["status"] == "checked" and d.get("blocked", False) for d in checked
        ),
        "blocked_without_writer_attempt": sum(
            any(d.get("blocked") for d in t["diagnostics"])
            and not any(d["stage"] == "writer" for d in t["diagnostics"])
            for t in turns
        ),
        "cells": sum(len(d.get("cells", [])) for d in checked),
        "rows": sum(len(d.get("bindings", [])) for d in checked),
        "rejected_claims": dict(
            Counter(reason for d in checked for reason in d.get("rejections", []))
        ),
        "receipt_sources": dict(
            Counter(
                t["transfer_source"]
                for t in turns
                if t["team"] and t["kind"] == "acknowledged"
            )
        ),
    }


def replay_agreement(original, replay):
    """Compare observable outcomes, excluding calls with intentional redactions."""
    eligible = matched = turns = 0
    for x, y in zip(original, replay, strict=True):
        if x["id"] != y["id"]:
            raise ValueError("Different recording")
        if any(None in t["proposals"] for t in x["turns"]):
            continue
        eligible += 1
        turns += len(x["turns"])
        matched += all(
            t[k] == u[k]
            for t, u in zip(x["turns"], y["turns"], strict=True)
            for k in ("kind", "reply", "team", "sources", "outcomes")
        )
    return {
        "eligible_calls": eligible,
        "matching_calls": matched,
        "excluded_calls": len(original) - eligible,
        "turns": turns,
    }


def main():
    output = {"bank": "SIMULATED"}
    all_rows = []
    for name in validation.FILES:
        rows = rubrics.read(validation.PRIVATE / (name + ".jsonl"))
        output[name] = summary(rows)
        replay = validation.PRIVATE / (name + "-replay.jsonl")
        if replay.exists():
            output[name]["offline_replay"] = replay_agreement(
                rows, rubrics.read(replay)
            )
        all_rows.extend(rows)
    output["total"] = summary(all_rows)
    validation.OUTPUT.with_name("coverage.json").write_text(
        json.dumps(output, indent=2) + "\n"
    )
    print(json.dumps(output["total"]))


def compare():
    """Compute paired before/after checks without imputing suppressed calls."""
    before = []
    after = []
    output = {
        "bank": "SIMULATED",
        "comparison": "offline only, excluding calls with suppressed proposals",
    }
    for name, file in validation.FILES.items():
        cases = rubrics.read(Path("../logs") / file)
        old = rubrics.read(validation.PRIVATE / (name + ".jsonl"))
        new = rubrics.read(validation.PRIVATE / (name + "-fixed.jsonl"))
        start = len(before)
        for case, a, b in zip(cases, old, new, strict=True):
            assert case["id"] == a["id"] == b["id"]
            if any(None in t["proposals"] for t in a["turns"]):
                continue
            for dest, row in ((before, a), (after, b)):
                row["tests"] = rubrics.assertions(case, row, {})
                dest.append(row)
        output[name] = {
            "calls": len(before) - start,
            "before": rubrics.aggregate(before[start:]),
            "after": rubrics.aggregate(after[start:]),
        }
    output["total"] = {
        "calls": len(before),
        "turns": sum(len(x["turns"]) for x in before),
        "before": rubrics.aggregate(before),
        "after": rubrics.aggregate(after),
    }
    print(json.dumps(output["total"]))
    validation.OUTPUT.with_name("replay.json").write_text(
        json.dumps(output, indent=2) + "\n"
    )


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--compare"]:
        compare()
    else:
        main()
