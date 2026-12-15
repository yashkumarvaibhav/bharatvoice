"""Aggregate private validation checkpoints without emitting transcripts or case IDs."""

import argparse
import json
from collections import Counter
from pathlib import Path

from dialogue.answers import DIGEST, approved_passages
from dialogue.generation import core, rate_ids
from kb.chunks import parent, sections
from scripts.benchmark.products import matches
from scripts.benchmark.rubrics import assertions, read
from scripts.speech_scores import stats


def compare(gold, reference, hybrid):
    rows = approved_passages()

    def sections_for(ids):
        return {parent(rows[k]) for k in ids}

    base = {x["id"]: x for x in reference}
    current = {x["id"]: x for x in hybrid}
    assert len(base) == len(reference) and base.keys() <= current.keys() == {
        x["id"] for x in gold
    }
    scores = Counter()
    for entry in gold:
        if entry["route"] != "answer":
            continue
        scores["questions"] += 1
        key = entry["id"]
        paired = key in base
        scores["paired"] += paired
        for name, arm in (("whole", base), ("hybrid", current)):
            if key not in arm:
                continue
            t = arm[key]["turns"][0]
            passed = next(
                x["pass"]
                for x in assertions(entry, arm[key], {})
                if x["rubric"] == "R2"
            )
            scores[name + "_R2"] += passed
            scores[name + "_paired_R2"] += passed and paired
            scores[name + "_R2_and_key"] += passed and matches(
                entry["key_fact"], t["reply"]
            )
        turn = current[key]["turns"][0]
        viewed = set(turn["sources"])
        for d in turn["diagnostics"]:
            if d.get("stage") == "grounding":
                viewed.update(rate_ids())
                viewed.update(d.get("shown", []))
        need = sections_for(entry["passages"])
        seen = sections_for(viewed)
        scores["primary_sections"] += len(need)
        scores["primary_sections_seen"] += len(need & seen)
        scores["all_sections_or_alternative"] += any(
            sections_for(bundle) <= seen
            for bundle in [entry["passages"], *entry.get("alt_passages", [])]
        )
        outside = sections_for(set(entry["passages"]) - rate_ids())
        scores["outside_core"] += len(outside)
        scores["outside_core_seen"] += len(outside & seen)
    return scores


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--reference", type=Path, nargs="+", default=[])
    parser.add_argument("--hybrid", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads((args.hybrid / "rubrics.json").read_text())
    assert report["mode"] == "hybrid" and not report["reviewed"]
    reference = [r for path in args.reference for r in read(path)]
    current = read(args.hybrid / "questions.jsonl")
    comparison = compare(read(args.questions), reference, current)
    if not reference:
        # With only validation checkpoints the whole corpus is the theoretical
        # visibility ceiling. Do not invent a matched whole-KB writer score.
        for name in list(comparison):
            if "paired" in name or name.startswith("whole"):
                del comparison[name]
        comparison["whole_available_sections"] = comparison["primary_sections"]
    turns = [t for row in report["rows"] for t in row["turns"]]
    writers = [d for t in turns for d in t["diagnostics"] if d.get("stage") == "writer"]
    output = {
        "bank": "SIMULATED",
        "model": report["model"],
        "hash": DIGEST,
        "passages": len(approved_passages()),
        "parent_sections": len(sections()),
        "rate_rows": len(rate_ids()),
        **({"core_bytes": len(core().encode())} if reference else {}),
        "reference_completed": len(reference),
        "hybrid_completed": len(current),
        "conversations": len(report["rows"]) - len(current),
        "comparison": comparison,
        "rubrics": report["counts"],
        "answer_ms": report["uncached_ms"],
        "writer_turn_ms": stats(
            [
                t["ms"]
                for t in turns
                if any(d.get("stage") == "writer" for d in t["diagnostics"])
            ]
        ),
        "writer_requests": len(writers),
        "cached_tokens": stats([d.get("cached") for d in writers]),
        "turns_with_sections": sum(
            bool(d.get("shown")) for t in turns for d in t["diagnostics"]
        ),
        "rejections": Counter(
            reason
            for t in turns
            for d in t["diagnostics"]
            for reason in d.get("rejections", [])
        ),
        "claim_log_columns": ["turn_index", "part_index", "claim_index", "reason"],
        "claim_log": [
            [number, c["part"], c["claim"], c["reason"]]
            for number, t in enumerate(turns)
            for d in t["diagnostics"]
            for c in d.get("rejected_claims", [])
        ],
        "stale": sum(t["kind"] == "stale" for t in turns),
        "empty_keypad": sum(
            bool(t.get("keypad")) and not t["reply"].strip() for t in turns
        ),
        "ledger_columns": [
            "provider",
            "stage",
            "reservations",
            "nanodollars",
            "prompt",
            "completion",
        ],
        "step_ledger": json.loads((args.hybrid / "usage.json").read_text()),
    }
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
