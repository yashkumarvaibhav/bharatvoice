"""Explicitly capped SIMULATED text comparisons. No judge. Product mode includes live recovery and fallback."""

import argparse
import json
import os
from collections import Counter
from decimal import Decimal
from pathlib import Path

import psycopg

from app.live import product_writer
from dialogue import budget
from dialogue.answers import DIGEST
from dialogue.cache_writer import LIMIT, WRITERS
from dialogue.llm import Model
from kb.compact import check_index
from scripts.benchmark import rubrics
from scripts.benchmark.proposals import Tape, as_calls
from scripts.speech_scores import stats

PLAN = {
    "inr_per_usd": 92.33,
    "connected_minutes_month": 100000,
    "seconds_call": 105,
    "carrier_inr_min": 0.38,
    "pulse_seconds": 30,
    "recognition_inr_min": 0.49,
    "audio_seconds_min": 60,
    "tts_inr_per_1k_chars": 0.65,
    "characters_min": 300,
    "primary_requests_min": 2.5,
    "contingency": 0.1,
    "infrastructure_inr_month": 25000,
    "number_inr_month": 200,
    "scope": "Automated domestic leg, excluding GST, forwarding and human time. Assume observed Ember fallback, retry and recovery usage per active turn repeats. Include each receipt once. Disabled paths contribute zero.",
}
FX = PLAN["inr_per_usd"]


def projection(usd_per_request):
    """Substitute the observed cost of one writer turn, including failed attempts."""
    import math

    p = PLAN
    seconds = p["seconds_call"]
    pulse = p["pulse_seconds"]
    carrier = math.ceil(seconds / pulse) * pulse * p["carrier_inr_min"] / seconds
    primary = usd_per_request * p["primary_requests_min"] * FX
    voice = p["characters_min"] * p["tts_inr_per_1k_chars"] / 1000
    recognition = p["recognition_inr_min"] * p["audio_seconds_min"] / 60
    fixed = (p["infrastructure_inr_month"] + p["number_inr_month"]) / p[
        "connected_minutes_month"
    ]
    return carrier + fixed + (1 + p["contingency"]) * (primary + recognition + voice)


def measurements(attempts):
    """Attribute extra work within the measured total, never as a surcharge."""
    usage = totals(attempts)
    groups = {
        "ember_fallback": [
            a
            for a in attempts
            if a.get("model") == WRITERS["ember"][0][1] and a.get("fallback_reason")
        ],
        "recovery_writer": [
            a for a in attempts if a.get("recovery") and a.get("stage") == "writer"
        ],
        "recovery_embedding": [a for a in attempts if a.get("stage") == "embedding"],
    }
    usage["included"] = {
        name: {"attempts": len(group), **totals(group)}
        for name, group in groups.items()
    }
    return usage


def totals(attempts):
    usage = {
        k: sum(d.get(k, 0) or 0 for d in attempts)
        for k in (
            "prompt",
            "completion",
            "cached",
            "nanodollars",
            "unreceipted_bound",
            "write_uncertainty",
        )
    }
    usage["cache_ratio"] = (
        usage["cached"] / usage["prompt"] if usage["prompt"] else None
    )
    usage["usd"] = usage["nanodollars"] / 1e9
    usage["inr"] = usage["usd"] * FX
    usage["upper_usd"] = (
        usage["nanodollars"] + usage["unreceipted_bound"] + usage["write_uncertainty"]
    ) / 1e9
    usage["written"] = (
        sum(d.get("written") or 0 for d in attempts)
        if all(d.get("written") is not None for d in attempts)
        else None
    )
    return usage


def writers(turn):
    return [d for d in turn["diagnostics"] if d["stage"] == "writer"]


def billable(turn):
    return [d for d in turn["diagnostics"] if d["stage"] in ("writer", "embedding")]


def annotate(turn, preset, mode):
    attempts = writers(turn)
    success = next((d for d in reversed(attempts) if d["status"] == "ok"), None)
    ground = next(
        (d for d in reversed(turn["diagnostics"]) if d["stage"] == "grounding"), {}
    )
    turn.update(
        recovery=ground.get("recovery"),
        recovery_failure=ground.get("recovery_failure"),
        recovery_provider=ground.get("recovery_provider"),
        answered_by=ground.get("answered_by"),
        fallback_reason=ground.get("fallback_reason"),
        preset=preset,
        knowledge=mode,
        provider=success["provider"] if success else None,
        model=(success.get("reported_model") or success["model"]) if success else None,
        model_source=("receipt" if success.get("reported_model") else "request")
        if success
        else None,
        usage=measurements(billable(turn)),
    )


def summarize(rows, preset, mode):
    turns = [t for r in rows for t in r["turns"]]
    active = [t for t in turns if writers(t)]
    attempts = [d for turn in active for d in writers(turn)]
    usage = measurements([d for t in active for d in billable(t)])
    n = len(turns)
    route, reasoning = WRITERS[preset]
    valid = bool(active) and not any(d["status"] == "budget" for d in attempts)
    return {
        "writer": preset,
        "provider": route[0],
        "requested_model": route[1],
        "reasoning": reasoning or "default",
        "knowledge": mode,
        "usd_per_million_input_cached_output": [r / 1000 for r in route[3:]],
        "models": dict(Counter(t["model"] for t in turns if t["model"])),
        "model_unreported": sum(t["model_source"] == "request" for t in turns),
        "calls": len(rows),
        "turns": n,
        "writer_turns": len(active),
        "structural": rubrics.aggregate(rows),
        "outcomes": dict(Counter(e["state"] for t in turns for e in t["outcomes"])),
        "attempts": dict(Counter(str(d["status"]) for d in attempts)),
        "recoveries": dict(Counter(t["recovery"] for t in turns if t.get("recovery"))),
        "recovery_failures": sum(bool(t.get("recovery_failure")) for t in turns),
        "fallbacks": dict(
            Counter(t["fallback_reason"] for t in turns if t.get("fallback_reason"))
        ),
        "empty_proposals": sum(d["status"] == "empty" for d in attempts),
        "invalid_proposals": sum(d["status"] == "invalid" for d in attempts),
        "blank_top_level": sum(d.get("blank_reply", False) for d in attempts),
        "omitted_top_level": sum(d.get("reply_omitted", False) for d in attempts),
        "failed_proposals": sum(d["status"] != "ok" for d in attempts),
        "failed_writer_turns": sum(not t["model"] for t in active),
        "empty_replies": sum(not t["reply"].strip() for t in turns),
        "latency_ms": stats([t["ms"] for t in turns]),
        "writer_turn_ms": stats([t["ms"] for t in active]),
        "usage": usage,
        "repeat_cache_ratio": measurements(attempts[1:])["cache_ratio"],
        "usd_turn": usage["usd"] / n,
        "inr_turn": usage["inr"] / n,
        "usd_writer_turn": usage["usd"] / len(active) if active else None,
        "inr_connected_min": projection(usage["usd"] / len(active)) if valid else None,
        "upper_inr_connected_min": projection(usage["upper_usd"] / len(active))
        if valid
        else None,
    }


def evaluation_writer(path, preset, mode, dsn, deadline):
    if path == "product":
        if (preset, mode) != ("luna-low", "compact"):
            raise ValueError("Product uses Luna low compact with Ember fallback")
        return product_writer(dsn)
    model = Model("openai", "live")
    model.comparison_writer = preset
    model.knowledge_mode = mode
    model.kb_dsn = dsn
    model.writer_deadline = deadline
    model.structured_queries = True
    return model


def run_cell(
    cases, labels, directory, preset, mode, dsn, record, deadline, path="comparison"
):
    model = evaluation_writer(path, preset, mode, dsn, deadline)
    model.evaluation_headers = rubrics.development_headers
    if record:
        model.tape = Tape()
    # A fresh SIMULATED bank per cell. The separate KB connection is read only.
    path = directory / f"{preset}-{mode}.jsonl"
    partial = path.with_suffix(".partial")
    try:
        rubrics.record(partial, as_calls(cases), model, True)
    finally:
        model.close()
    rows = rubrics.read(partial)
    with path.open("x") as out:
        path.chmod(0o600)
        for case, row in zip(cases, rows, strict=True):
            if case["id"] != row["id"]:
                raise ValueError("Mismatched validation calls")
            for turn in row["turns"]:
                annotate(turn, preset, mode)
            row["tests"] = rubrics.assertions(case, row, labels)
            print(json.dumps(row, ensure_ascii=False), file=out)
    partial.unlink()
    return summarize(rows, preset, mode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True, type=Path)
    parser.add_argument("--teams", type=Path)
    parser.add_argument(
        "--path", choices=("comparison", "product"), default="comparison"
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="New private directory outside the checkout",
    )
    parser.add_argument("--writers", nargs="+", choices=WRITERS)
    parser.add_argument("--modes", nargs="+", choices=("whole", "compact"))
    parser.add_argument("--limit", type=int, help="First N complete validation calls")
    parser.add_argument(
        "--max-usd",
        type=Decimal,
        required=True,
        help="Combined ceiling for all cells, in whole cents of USD",
    )
    parser.add_argument("--deadline", type=float, default=30)
    parser.add_argument("--record-proposals", action="store_true")
    parser.add_argument("--paid", action="store_true")
    args = parser.parse_args()
    if not args.paid or os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        parser.error("Paid runs require --paid outside CI")
    if args.path == "product":
        if args.writers not in (None, ["luna-low"]) or args.modes not in (
            None,
            ["compact"],
        ):
            parser.error("Product mode fixes writer and evidence")
        args.writers, args.modes, args.deadline = ["luna-low"], ["compact"], LIMIT
    elif not args.writers:
        parser.error("Select comparison writers")
    args.modes = args.modes or ["whole", "compact"]
    cents = args.max_usd * 100
    if (
        not cents.is_finite()
        or not 1 <= cents <= 100000
        or int(cents) != cents
        or not 0 < args.deadline <= 120
    ):
        parser.error("Invalid cap or deadline")
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("Keep private recordings outside the repository")
    if args.limit is not None and args.limit < 1:
        parser.error("Expected a positive limit")
    if any(w != "ember" for w in args.writers):
        if os.getenv("BV_EVAL_KEY", "demo") != "demo":
            parser.error("Only the demo OpenAI key is allowed")
        rubrics.development_headers()
    if "ember" in args.writers and not os.getenv("META_MODEL_API_KEY"):
        parser.error("Load the standard Meta key before selecting Ember")
    dsn = os.getenv("BV_KB_DSN")
    if "compact" in args.modes:
        if not dsn:
            parser.error("Set BV_KB_DSN for the indexed public pgvector database")
        with psycopg.connect(dsn, connect_timeout=3) as db:
            check_index(db)
    cases = rubrics.read(args.cases)[: args.limit]
    if not cases:
        parser.error("Empty validation file")
    labels = {r["id"]: r["team"] for r in rubrics.read(args.teams)}
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    budget.configure_demo(args.output / "ledger.sqlite3", int(cents), int(cents))
    report = {
        "bank": "SIMULATED",
        "kb": DIGEST,
        "path": args.path,
        "fallback": args.path == "product" and bool(os.getenv("META_MODEL_API_KEY")),
        "recovery": args.path == "product",
        "structured_queries": os.getenv("BV_STRUCTURED_QUERIES", "1") != "0",
        "deadline_seconds": args.deadline,
        "max_usd": float(args.max_usd),
        "plan": PLAN,
        "runs": [],
        "billing": "Receipt estimates. Unknown OpenAI cache writes bounded at 1.25x ordinary input, unreceipted calls held cold. No grading.",
    }
    for preset in dict.fromkeys(args.writers):
        for mode in dict.fromkeys(args.modes):
            cell = run_cell(
                cases,
                labels,
                args.output,
                preset,
                mode,
                dsn,
                args.record_proposals,
                args.deadline,
                args.path,
            )
            report["runs"].append(cell)
            report["total_usd"] = sum(c["usage"]["usd"] for c in report["runs"])
            report["reserved_upper_usd"] = sum(r[3] for r in budget.totals()) / 1e9
            (args.output / "summary.json").write_text(
                json.dumps(report, indent=2) + "\n"
            )
            print(
                preset,
                mode,
                cell["turns"],
                "turns",
                report["reserved_upper_usd"],
                "USD cumulative upper",
                flush=True,
            )
            if cell["attempts"].get("budget"):
                raise SystemExit("Combined budget exhausted. See partial summary.")


if __name__ == "__main__":
    main()
