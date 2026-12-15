"""Aggregate private validation checkpoints without emitting transcripts or case IDs."""

import argparse
import json
from collections import Counter
from pathlib import Path

from dialogue.answers import DIGEST, approved_passages
from dialogue.generation import core, rate_ids
from kb.chunks import parent, sections
from scripts.benchmark.products import matches
from scripts.benchmark.rubrics import aggregate, assertions, read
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
                viewed.update(rows if d.get("tier") == "cache" else rate_ids())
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


def checkpoint_report(directory, questions, conversations, teams):
    """Score completed checkpoints only, without invoking the writer or replaying a turn."""
    labels = {r["id"]: r["team"] for r in read(teams)}
    rows = []
    for name, source in (("questions", questions), ("conversations", conversations)):
        expected = read(source)
        completed = read(directory / (name + ".jsonl"))
        assert [r["id"] for r in completed] == [
            r["id"] for r in expected[: len(completed)]
        ]
        for row, item in zip(expected[: len(completed)], completed, strict=True):
            rows.append(
                {"tests": assertions(row, item, labels), "turns": item["turns"]}
            )
    turns = [t for r in rows for t in r["turns"]]
    writers = [d for t in turns for d in t["diagnostics"] if d.get("stage") == "writer"]
    assert writers and all(d["model"] == writers[0]["model"] for d in writers)
    assert all(
        d["tier"] == "cache" and d["kb_hash"] == DIGEST
        for t in turns
        for d in t["diagnostics"]
        if d.get("stage") == "grounding" and "tier" in d
    )
    times = [
        t["ms"]
        for t in turns
        if t["kind"] == "answer"
        and any(d.get("stage") == "writer" for d in t["diagnostics"])
    ]
    return {
        "mode": "cache",
        "reviewed": False,
        "model": writers[0]["model"],
        "rows": rows,
        "uncached_ms": stats(times),
        "counts": aggregate(rows),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--reference", type=Path, nargs="+", default=[])
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--hybrid", type=Path)
    modes.add_argument("--cache", type=Path)
    parser.add_argument("--conversations", type=Path)
    parser.add_argument("--teams", type=Path)
    args = parser.parse_args()
    directory = args.cache or args.hybrid
    if args.cache and args.conversations and args.teams:
        report = checkpoint_report(
            directory, args.questions, args.conversations, args.teams
        )
    else:
        report = json.loads((directory / "rubrics.json").read_text())
    assert (
        report["mode"] == ("cache" if args.cache else "hybrid")
        and not report["reviewed"]
    )
    reference = [r for path in args.reference for r in read(path)]
    current = read(directory / "questions.jsonl")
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
        "step_ledger": json.loads((directory / "usage.json").read_text()),
    }
    if args.cache:
        output["cache_completed"] = output.pop("hybrid_completed")
        output["comparison"] = {
            k.replace("hybrid_", "cache_"): v for k, v in comparison.items()
        }
        output["mode"] = "cache"
        if args.conversations:
            output["planned_conversations"] = len(read(args.conversations))
        output["retry_turns"] = sum(
            bool(d.get("retry")) for t in turns for d in t["diagnostics"]
        )
        output["writer_errors"] = sum(d["status"] != "ok" for d in writers)
        output["cached_input_tokens"] = sum(d.get("cached", 0) for d in writers)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
