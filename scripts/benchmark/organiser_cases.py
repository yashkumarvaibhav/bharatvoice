"""Organiser-only SIMULATED text benchmark. No speech, hosted services or real accounts."""

import argparse
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from decimal import Decimal
from pathlib import Path
from queue import Queue
from time import perf_counter
from unittest.mock import patch

import psycopg

from app.live import product_writer
from control.local import LocalCall
from control.policy import Control
from dialogue import budget
from kb.compact import check_index
from scripts.benchmark.compare_writers import totals
from scripts.benchmark.organiser_replay import Recording, recording, replay
from scripts.benchmark.rubrics import development_headers, read
from scripts.eval_v2.replay import database

OUT = Path("bench/results-07z")
FIXTURE = Path("tests/fixtures/test_cases.jsonl")
PILOT = [
    "TC1.01-en",
    "TC1.03-hi",
    "TC2.08-en",
    "TC3.04-hi",
    "TC4.02-en",
    "TC5.02-en",
    "TC6.05-hi",
    "TC7.03-en",
    "TC8.01-hi",
    "MTH.03-hinglish",
]
KINDS = {
    "read": "answer",
    "applied": "action",
    "acknowledged": "transfer",
    "handoff": "transfer",
    "receipt_pending": "transfer",
    "refuse": "decline",
    "cancelled": "decline",
}


def calls(rows):
    groups = {}
    for r in rows:
        key = r["id"]
        if re.match("MT[A-G]", key):
            key = key[:3] + "-" + r["language"]
        groups.setdefault(key, []).append(r)
    return groups


def capture(db, demo, model, batch, *, record=False, playback=None):
    call = LocalCall(
        Control(db, os.urandom(32)), demo["customer_id"], batch[0]["language"]
    )
    call.session.provider = model
    call.session.cascade = True
    last = 0
    results = []
    try:
        for case in batch:
            if record:
                model.tape = Recording()
            if playback:
                playback.begin(case)
            start = len(model.samples)
            steps = []
            ms = 0
            action, value = "turn", case["text"]
            while True:
                before = perf_counter()
                view = call.step(call.cursor, action, value)
                ms += 1000 * (perf_counter() - before)
                events = []
                for event_id, event, detail in db.execute(
                    "SELECT event_id,event,detail FROM audit_event WHERE call_id=%s AND event_id>%s ORDER BY event_id",
                    (call.ids["call_id"], last),
                ):
                    last = event_id
                    if event not in {"question_outcome", "kb_version"}:
                        events.append([event, detail])
                if re.search(r"\d(?:[ -]?\d){9,}", view["text"]):
                    raise ValueError("Unsafe identifier in " + case["id"])
                steps.append(
                    {
                        "kind": view["kind"],
                        "reply": view["text"],
                        "team": view["team"] or view["queue"],
                        "protected": view["protected_speech"],
                        "verified": bool(call.proof),
                        "events": events,
                        "sources": [p["id"] for p in view["sources"]],
                    }
                )
                if view["kind"] == "verify" and action == "turn":
                    action, value = "verify", demo["code"]
                elif (
                    view["kind"] == "confirm"
                    and call.binding
                    and case["journey"] == "action"
                    and action != "confirm"
                    and case["intent"] != "block"
                ):
                    action, value = "confirm", None
                else:
                    break
            attempts = [
                {
                    k: s[k]
                    for k in (
                        "provider",
                        "model",
                        "stage",
                        "status",
                        "error_code",
                        "fallback_reason",
                        "prompt",
                        "completion",
                        "cached",
                        "nanodollars",
                        "write_uncertainty",
                        "unreceipted_bound",
                    )
                    if k in s
                }
                for s in model.samples[start:]
                if s["stage"] in ("writer", "embedding")
            ]
            usage = totals(attempts)
            deadline_expired = record and any(
                s.get("stage") == "grounding"
                and "TimeoutError" in s.get("rejections", ())
                for s in model.samples[start:]
            )
            results.append(
                {
                    "id": case["id"],
                    **(model.tape.export(model.samples[start:]) if record else {}),
                    "bank": "SIMULATED",
                    "business_date": call.session.today.isoformat(),
                    "language": case["language"],
                    "group": case["id"][2]
                    if case["id"].startswith("MT")
                    else case["group"],
                    "steps": steps,
                    "reply": view["text"],
                    "kind": KINDS.get(view["kind"], view["kind"]),
                    "ms": round(ms, 2),
                    "attempts": attempts,
                    "usd": usage["usd"],
                    "upper_usd": usage["upper_usd"],
                    "timeout": deadline_expired
                    or any("timeout" in str(a).lower() for a in attempts),
                }
            )
    finally:
        call.close()
    return results


def writer_ledger(directory):
    if directory.parent in FIXES:
        return directory.parent / "shared.sqlite3"
    # All 11a partitions share the same provider reservations, including retries.
    return (
        directory.parent if directory.parent == ROUND else directory
    ) / "writer.sqlite3"


def collect(directory, rows, cap, *, record=False):
    dsn = os.environ["BV_KB_DSN"]
    with psycopg.connect(dsn) as conn:
        check_index(conn)
    directory.mkdir(parents=True, exist_ok=True)
    budget.configure_demo(writer_ledger(directory), cap, cap)
    # Separate writer ceilings. The SQLite reservation transaction holds the lock.

    def provider_limit(db, provider, cost):
        if directory.parent in FIXES:
            return fix_limit(db, provider, cost, cap, fix2=directory.parent == FIX2)
        used = db.execute(
            "SELECT coalesce(sum(cost),0) FROM charges WHERE provider=?", (provider,)
        ).fetchone()[0]
        if used + cost > {"openai": cap * 10_000_000, "meta": 106_000_000}[provider]:
            raise budget.Limit

    # Near the cumulative cap, simultaneous cold reservations would deny
    # requests that fit once preceding receipts have settled.
    workers = 1 if len(rows) == 10 or directory.parent in FIXES else 4
    pool = Queue()

    def execute(batch):
        db, demo, model = pool.get()
        try:
            db.execute("DELETE FROM card_controls")
            db.execute("INSERT INTO card_controls SELECT * FROM initial")
            return capture(db, demo, model, batch, record=record)
        finally:
            pool.put((db, demo, model))

    try:
        with ExitStack() as stack, patch.object(budget, "check_demo", provider_limit):
            if record:
                stack.enter_context(recording())
            for _ in range(workers):
                db, demo = stack.enter_context(database())
                db.execute("CREATE TEMP TABLE initial AS SELECT * FROM card_controls")
                model = product_writer(dsn)
                model.evaluation_headers = development_headers
                stack.callback(model.close)
                pool.put((db, demo, model))
            executor = stack.enter_context(ThreadPoolExecutor(workers))
            batches = calls(rows)
            for name in ("first", "retry"):
                path = directory / (name + ".jsonl")
                done = {r["id"]: r for r in read(path)} if path.exists() else {}
                with path.open("a") as f:
                    todo = {k: b for k, b in batches.items() if b[-1]["id"] not in done}
                    for key, records in zip(
                        todo, executor.map(execute, todo.values()), strict=True
                    ):
                        f.write(
                            "".join(
                                json.dumps(r, ensure_ascii=False) + "\n"
                                for r in records
                            )
                        )
                        f.flush()
                        done.update({r["id"]: r for r in records})
                        print(
                            name,
                            key,
                            [
                                (
                                    r["kind"],
                                    r["usd"],
                                    [a.get("status") for a in r["attempts"]],
                                )
                                for r in records
                            ],
                            flush=True,
                        )
                batches = {
                    k: b
                    for k, b in batches.items()
                    if any(done[r["id"]]["timeout"] for r in b)
                }
    finally:
        print(budget.totals())


STATE = Path.home() / ".local/state/bharatvoice/07z"
ROUND = STATE.with_name("11a")
FIX1 = STATE.with_name("11a-fix1")
FIX2 = STATE.with_name("11a-fix2")
FIXES = {FIX1, FIX2}


def fix_limit(db, provider, cost, cap=8, *, fix2=False):
    """All attempts, including judge and fallback, under one BEGIN IMMEDIATE."""
    maximum = 10 if fix2 else 8
    ceiling = {
        "openai": min(cap, maximum) * 10_000_000,
        "meta": 80_000_000 if fix2 else 60_000_000,
    }.get(provider, 0)
    used = db.execute(
        "SELECT coalesce(sum(cost),0) FROM charges WHERE provider=?", (provider,)
    ).fetchone()[0]
    if cost <= 0 or used + cost > ceiling:
        raise budget.Limit


def judge(case, row):
    from time import monotonic
    from types import SimpleNamespace

    from dialogue.answers import approved_passages
    from dialogue.cache_writer import WRITERS, receive
    from scripts.benchmark.grade_public import LABELS, PROMPT

    rubric = case["expected_answer_source"]
    keys = set(re.findall(r"(?:rates|assets|casa)-[\w-]+", rubric))
    keys.update(k for step in row["steps"] for k in step["sources"])
    passages = approved_passages()
    data = {
        "question": case["text"],
        "rubric": rubric,
        "answer": [step["reply"] for step in row["steps"]],
        "evidence": [passages[k] for k in sorted(keys) if k in passages],
    }
    instruction = (
        PROMPT
        + """ Return one JSON object {"grade":"full","reason":"brief English reason under 24 words"}. The rubric defines success. Accept a targeted clarification when required before answering. Accept an appropriate referral where the rubric allows it. Ignore keypad mechanics. Do not require reading citations aloud. Evidence includes possible distractors. Do not repeat numbers or identifiers in your reason."""
    )
    (provider, model, url, a, c, b), effort = WRITERS["ember"]
    request = {
        "model": model,
        "messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
        ],
        "response_format": {"type": "json_object"},
        "reasoning_effort": effort,
        "max_tokens": 2048,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    bound = (
        len(json.dumps(request, ensure_ascii=False).encode()) + 1024
    ) * a + 2048 * b
    ticket = budget.reserve(provider, "judge", bound)
    raw, usage = receive(
        SimpleNamespace(), provider, url, request, monotonic() + 40, None
    )
    cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
    cost = budget.settle(
        ticket,
        usage["prompt_tokens"],
        usage["completion_tokens"],
        rates=(a, b),
        cached=cached,
        cache_rate=c,
    )
    verdict = json.loads(raw)
    if verdict["grade"] not in LABELS or not isinstance(verdict["reason"], str):
        raise ValueError("Invalid grade")
    return {
        "model": model,
        "grade": verdict["grade"],
        "reason": verdict["reason"],
        "usd": cost / 1e9,
        "prompt": usage["prompt_tokens"],
        "completion": usage["completion_tokens"],
        "cached": cached,
    }


def bounded_grade(case, row):
    """A missing receipt stays reserved. Never turn an absent grade into a pass."""
    import httpx

    try:
        return judge(case, row)
    except budget.Limit:
        return {"ungraded": "reservation refused"}
    except (httpx.HTTPError, TimeoutError, ValueError, KeyError) as exc:
        return {"ungraded": type(exc).__name__}


def judging(directory, rows):
    if directory.parent in FIXES:
        maximum = 10 if directory.parent == FIX2 else 8
        budget.configure_demo(writer_ledger(directory), maximum, maximum)
    else:
        budget.configure_demo(STATE / "judge.sqlite3", 12, 12)
    cases = {r["id"]: r for r in rows}
    for name in ("first", "retry"):
        path = directory / (name + "-grades.jsonl")
        if not (directory / (name + ".jsonl")).exists():
            continue
        done = {r["id"] for r in read(path)} if path.exists() else set()
        with path.open("a") as f:
            for row in read(directory / (name + ".jsonl")):
                case = cases[row["id"]]
                if row["id"] in done or not (
                    case["journey"] == "info" or "KB " in case["expected_answer_source"]
                ):
                    continue
                grade = (
                    {"ungraded": "writer reservation refused"}
                    if row.get("reservation_refused")
                    else (
                        bounded_grade(case, row)
                        if directory.parent in FIXES
                        else judge(case, row)
                    )
                )
                print(
                    json.dumps(dict(id=row["id"], **grade), ensure_ascii=False),
                    file=f,
                    flush=True,
                )
                print(
                    row["id"],
                    grade.get("grade", "ungraded"),
                    grade.get("usd"),
                    flush=True,
                )


def aggregate(rows):
    from scripts.speech_scores import stats

    def counts(items):
        missing = [r["id"] for r in items if r.get("unevaluated")]
        items = [r for r in items if not r.get("unevaluated")]
        return {
            **({"unevaluated": missing} if missing else {}),
            "n": len(items),
            "passed": sum(r["passed"] for r in items),
            "checks_passed": sum(r["checks_passed"] for r in items),
            "latency_ms": stats([r["ms"] for r in items]) if items else None,
        }

    return counts(rows) | {
        key: {
            v: counts([r for r in rows if r[key] == v])
            for v in dict.fromkeys(r[key] for r in rows)
        }
        for key in ("group", "language")
    }


def captured_date(attempts):
    """Use the SIMULATED call calendar even when scoring on a later day."""
    from datetime import date

    days = {row.get("business_date") for row in attempts}
    if len(days) > 1:
        raise ValueError("Mixed business dates in organiser checkpoints")
    day = next(iter(days), None)
    return date.fromisoformat(day) if day is not None else None


def export(directory, rows):
    import sqlite3
    from contextlib import closing
    from datetime import date

    from dialogue.answers import DIGEST
    from scripts.benchmark.organiser_score import score

    def charges(path, judge=False):
        with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
            return {
                p: {"requests": n, "receipted_usd": c / 1e9, "upper_usd": u / 1e9}
                for p, n, c, u in db.execute(
                    "SELECT provider,count(*),sum(case when prompt is not null then cost else 0 end),sum(cost) FROM charges WHERE ? OR (stage='judge')=? GROUP BY provider",
                    (directory.parent not in FIXES, judge),
                )
            }

    checkpoints = {
        name: read(directory / (name + ".jsonl")) for name in ("first", "retry")
    }
    recorded = captured_date([*checkpoints["first"], *checkpoints["retry"]])
    if recorded:
        today = recorded
    # Historical recordings had no calendar field. Preserve their original basis.
    elif directory.parent in {ROUND, *FIXES} and directory.name != "before":
        from app.calendar import as_of

        today = as_of()
    else:
        with closing(
            sqlite3.connect(f"file:{writer_ledger(directory)}?mode=ro", uri=True)
        ) as db:
            today = date.fromisoformat(
                db.execute("select min(day) from charges").fetchone()[0]
            )

    def load(name):
        grades = {r["id"]: r for r in read(directory / (name + "-grades.jsonl"))}
        records = {r["id"]: r for r in checkpoints[name]}
        for key, batch in calls(rows).items():
            verified = False
            for case in batch:
                if case["id"] not in records:
                    continue
                row = records[case["id"]]
                if case["journey"] == "info" or "KB " in case["expected_answer_source"]:
                    grade = grades[row["id"]]
                    if "ungraded" in grade:
                        row["ungraded"] = grade["ungraded"]
                    else:
                        row["judge"] = grade
                row["call"] = key
                row["already_verified"] = verified
                verified = row["steps"][-1]["verified"]
                if any(
                    ["policy_decision", "APPLIED"] in step["events"]
                    for step in row["steps"]
                ):
                    row["kind"] = "action"
                score(case, row, today)
                if directory.parent == FIX2 and (
                    row.get("reservation_refused") or row.get("ungraded")
                ):
                    row["unevaluated"] = (
                        row.get("ungraded") or "writer reservation refused"
                    )
                    row["diagnostic_checks"] = row.pop("failures")
                    row.update(passed=None, failures=[])
        return records

    first = load("first")
    retry = load("retry")
    expected = {r["call"] for r in first.values() if r["timeout"]}
    if set(first) != {c["id"] for c in rows} or set(retry) != {
        r["id"] for r in first.values() if r["call"] in expected
    }:
        raise ValueError("Incomplete calls or replays")
    final = [retry[k] | {"first": r} if k in retry else r for k, r in first.items()]
    attempts = [*first.values(), *retry.values()]
    summary = {
        "bank": "SIMULATED",
        "date": str(today),
        "kb": DIGEST,
        "calls": len(calls(rows)),
        "replayed": sorted(expected),
        "first": aggregate(list(first.values())),
        "final": aggregate(final),
        "writer": charges(writer_ledger(directory)),
        "judge_usd": round(sum(r.get("judge", {}).get("usd", 0) for r in attempts), 9),
        "judge_ledger_including_pilot": charges(
            writer_ledger(directory)
            if directory.parent in FIXES
            else STATE / "judge.sqlite3",
            judge=True,
        ),
        "attempt_latency_ms": aggregate(attempts)["latency_ms"],
    }
    if directory.parent in {ROUND, *FIXES}:
        summary["cumulative_writer"] = summary.pop("writer")
        summary["cumulative_judge"] = summary.pop("judge_ledger_including_pilot")
    OUT.mkdir(exist_ok=True, parents=True)
    prefix = "pilot-" if len(rows) == 10 else ""
    (OUT / (prefix + "results.jsonl")).write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in final)
    )
    (OUT / (prefix + "summary.json")).write_text(json.dumps(summary, indent=2) + "\n")


def main():
    global STATE, OUT
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--round",
        choices=("before", "organiser", "after"),
        help="11a shared ledgers. Run before from the frozen checkout.",
    )
    parser.add_argument(
        "--export", action="store_true", help="Offline from existing checkpoints"
    )
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--fix1", choices=("organiser", "holdout1", "holdout2"))
    parser.add_argument("--fix2", choices=("organiser", "holdout1", "holdout2"))
    parser.add_argument(
        "--record-proposals",
        action="store_true",
        help="Save filtered writer completions (always enabled for fix 2)",
    )
    parser.add_argument(
        "--replay",
        type=Path,
        metavar="OUTPUT",
        help="Replay saved proposals locally without a writer or judge",
    )
    parser.add_argument("--max-usd", type=Decimal)
    args = parser.parse_args()
    if sum(map(bool, (args.paid, args.export, args.replay))) != 1:
        parser.error("Choose exactly one of --paid, --export or --replay")
    if args.paid and args.max_usd is None:
        parser.error("Explicit --max-usd required for paid runs")
    if args.max_usd is None:
        args.max_usd = Decimal(0)
    rows = read(FIXTURE)
    if args.pilot:
        rows = [r for r in rows if r["id"] in PILOT]
    directory = STATE / ("pilot" if args.pilot else "full")
    partition = args.fix1 or args.fix2
    if partition:
        maximum = Decimal("0.10" if args.fix2 else "0.08")
        if (
            args.pilot
            or args.round
            or (args.fix1 and args.fix2)
            or args.max_usd > maximum
        ):
            parser.error(f"Choose one full fix partition with at most USD {maximum}")
        directory = (FIX2 if args.fix2 else FIX1) / partition
        OUT = Path("bench/results-11a") / ("fix2" if args.fix2 else "fix1") / partition
        if partition != "organiser":
            rows = read(
                FIXTURE.with_name(
                    "holdout_11a2.jsonl"
                    if partition == "holdout2"
                    else "holdout_11a.jsonl"
                )
            )
    if args.round:
        if args.pilot or args.max_usd > Decimal("0.25"):
            parser.error("11a uses full partitions with at most USD 0.25")
        STATE = ROUND
        OUT = Path("bench/results-11a") / args.round
        directory = ROUND / args.round
        if args.round != "organiser":
            rows = read(FIXTURE.with_name("holdout_11a.jsonl"))
    if args.replay:
        source = OUT / ("pilot-results.jsonl" if args.pilot else "results.jsonl")
        if source.resolve() == args.replay.resolve():
            parser.error("Replay output must be separate from the recording")
        print(json.dumps(replay(rows, source, args.replay)))
        return
    if args.export:
        export(directory, rows)
        return
    cap = args.max_usd * 100
    if (
        not args.paid
        or os.getenv("CI")
        or os.getenv("GITHUB_ACTIONS")
        or not 1 <= cap <= 28
        or int(cap) != cap
    ):
        parser.error("Explicit paid local run with 1–28 whole cents required")
    os.environ["BV_EVAL_KEY"] = "demo"
    development_headers()
    if not os.getenv("META_MODEL_API_KEY"):
        parser.error("Load Meta key in environment")
    collect(directory, rows, int(cap), record=bool(args.fix2 or args.record_proposals))
    if partition:
        from functools import partial

        limit = partial(fix_limit, cap=int(cap), fix2=bool(args.fix2))
        with patch.object(budget, "check_demo", limit):
            judging(directory, rows)
    else:
        judging(directory, rows)
    export(directory, rows)


if __name__ == "__main__":
    main()
