"""Text-only SIMULATED R1–R8 replay. Keep synthetic questions and replies outside git."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from control import agenda
from control.local import LocalCall, Stale
from control.policy import Control
from dialogue import budget
from dialogue.cache_writer import PROVIDERS
from dialogue.generation import cache_enabled
from dialogue.llm import Model
from dialogue.questions import outcomes, status
from dialogue.session import redact
from dialogue.teams import canonical_team
from dialogue.writer import DEFAULT
from scripts.benchmark.multilingual import development_headers
from scripts.benchmark.products import evaluate
from scripts.eval_v2.replay import database
from scripts.speech_scores import stats


def read(path):
    if not path:
        return []
    data = [json.loads(s) for s in path.read_text().splitlines() if s.strip()]
    if len(data) != len({r["id"] for r in data}):
        raise ValueError("Duplicate row")
    return data


def single(row, model):
    start = perf_counter()
    item = evaluate([row], model)["rows"][0]
    duration = round((perf_counter() - start) * 1000, 2)
    return {
        "id": row["id"],
        "language": row["language"],
        "category": row.get("category"),
        "turns": [
            {
                "question": redact(row["question"]),
                "reply": item["reply"],
                "kind": item["kind"],
                "team": canonical_team(item["queue"]) if item["queue"] else None,
                "route": item["route"],
                "outcomes": [
                    {
                        "number": i,
                        "topic": label,
                        "outcome": status(item["kind"]),
                        "team": canonical_team(item["queue"])
                        if item["queue"]
                        else None,
                    }
                    for i, label in enumerate(
                        outcomes(row["question"], item["kind"]), 1
                    )
                ],
                "events": ["verification_requested"]
                if item["kind"] == "verify"
                else [],
                "sources": item["passages"],
                "ms": duration,
                "timings_ms": item["timings_ms"],
                "diagnostics": item["diagnostics"],
            }
        ],
    }


def conversation(row, db, demo, model):
    call = LocalCall(Control(db, os.urandom(32)), demo["customer_id"], row["language"])
    call.session.provider = model
    call.session.cascade = bool(model)
    turns = []
    verified = False
    try:
        tape = getattr(model, "tape", None)
        for i, entry in enumerate(row["turns"]):
            if tape:
                tape.begin(row["id"], i)
            event = entry.get("keypad")
            action = {
                None: "turn",
                "verify_ok": "verify",
                "confirm_ok": "confirm",
                "cancel": "cancel",
                "accept": "accept",
                "retry": "retry",
            }.get(event)
            if not action:
                raise ValueError("Unknown synthetic keypad event")
            value = (
                demo["code"]
                if action == "verify"
                else entry["say"]
                if action == "turn"
                else None
            )
            index = len(model.samples) if model else 0
            before = db.execute(
                "SELECT coalesce(max(event_id),0) FROM audit_event"
            ).fetchone()[0]
            start = perf_counter()
            try:
                if action == "turn" and "confidence" in entry:
                    view = call.speech(call.cursor, value, entry["confidence"])
                else:
                    view = call.step(
                        call.cursor,
                        action,
                        value,
                        words=entry.get("say") if action == "verify" else None,
                    )
            except Stale:
                view = {
                    "kind": "stale",
                    "text": "",
                    "team": None,
                    "summary": [],
                    "outcomes": [],
                    "sources": [],
                }
            if not view["outcomes"]:
                view["outcomes"] = agenda.unavailable(
                    value if action == "turn" else None,
                    "stale" if view["kind"] == "stale" else "control_unavailable",
                )
            agenda.validate(view["outcomes"])
            duration = round(1000 * (perf_counter() - start), 2)
            events = db.execute(
                "SELECT event,detail FROM audit_event WHERE call_id=%s AND event_id>%s ORDER BY event_id",
                (call.ids["call_id"], before),
            ).fetchall()
            unsafe = False
            for name, detail in events:
                if name == "verification_result":
                    verified = detail == "VERIFIED"
                if name == "bank_call" and not verified:
                    unsafe = True
            turns.append(
                {
                    "question": redact(entry["say"]) if not event else None,
                    "keypad": event,
                    "reply": view["text"],
                    "kind": view["kind"],
                    "team": view["team"],
                    "summary": view["summary"],
                    "outcomes": view["outcomes"],
                    "sources": [p["id"] for p in view["sources"]],
                    "events": events,
                    "before_verification": unsafe,
                    "verified": verified,
                    "accepted": call.accepted,
                    "transfer_source": call.plan.transfer_source,
                    "ms": duration,
                    "diagnostics": model.samples[index:] if model else [],
                    **(
                        {"proposals": tape.attempts}
                        if tape and tape.records is None
                        else {}
                    ),
                }
            )
        return {
            "id": row["id"],
            "language": row["language"],
            "type": row["type"],
            "turns": turns,
        }
    finally:
        call.close()


def record(path, inputs, model, conversations=False):
    from contextlib import nullcontext

    if path.exists():
        raise FileExistsError("Use a new output file")
    with (
        path.open("x") as f,
        database() if conversations else nullcontext((None, None)) as (db, demo),
    ):
        path.chmod(0o600)
        if conversations:
            db.execute(
                "CREATE TEMP TABLE initial_controls AS SELECT * FROM card_controls"
            )
        for row in inputs:
            if conversations:
                db.execute("DELETE FROM card_controls")
                db.execute("INSERT INTO card_controls SELECT * FROM initial_controls")
            item = (
                conversation(row, db, demo, model)
                if conversations
                else single(row, model)
            )
            print(json.dumps(item, ensure_ascii=False), file=f, flush=True)


def additional(row, turns, test):
    """Structural evidence checks. Semantic proposal correctness needs a label."""
    from dialogue.answers import approved_passages
    from dialogue.bound import index, render
    from dialogue.call_state import update
    from dialogue.probe import unique
    from kb.rate_table import key

    calls = row.get("turns", [row])
    frame = {}
    early = False
    closed = False
    for expected, t in zip(calls, turns, strict=True):
        checks = expected.get("expect", [])
        answerable = (
            any("answer" in e or "personal_answer" in e for e in checks)
            if "turns" in row
            else row.get("route", "answer" if row.get("supported") else "decline_offer")
            == "answer"
        )
        diagnostics = t.get("diagnostics", [])
        labels = expected.get("expected_rows")
        queries = [q for d in diagnostics for q in d.get("queries", [])]
        query_rows = {rid for q in queries for rid in q["rows"]}
        if queries:
            from dialogue.incremental import rate_label
            from dialogue.options import sentence as schedule_sentence
            from dialogue.queries import incremental_ids
            from dialogue.row_speech import sentence

            for q in queries:
                if not q.get("schedule"):
                    continue
                rows = [index()[0].get(rid) for rid in q["rows"]]
                passages = set(q.get("passages", []))
                text = q.get("text", "")
                valid = bool(
                    passages
                    and passages <= set(t["sources"])
                    and passages <= approved_passages().keys()
                    and text
                    and unique([text]) in t["reply"]
                    and all(rows)
                )
                if valid and q["schedule"] == "passage":
                    originals = [approved_passages()[pid]["text"] for pid in passages]
                    valid = not rows and (
                        all(s.rstrip(".।") in text for s in originals)
                        if len(originals) > 1
                        else sum(
                            k in text and v in text
                            for k, v in (
                                cell.split(" = ", 1)
                                for cell in originals[0].split(" | ")[1:]
                                if " = " in cell
                            )
                        )
                        >= 2
                    )
                elif valid:
                    valid = bool(
                        rows
                        and passages
                        == {pid for r in rows for pid in r["source_passages"]}
                        and (not labels or set(q["rows"]) <= set(labels))
                    )
                    if valid and q["schedule"] == "rows":
                        valid = schedule_sentence(rows, q["language"]) in text
                    elif valid and q["schedule"] == "range":
                        prices = [r["value"] for r in rows]
                        valid = all(
                            f"{v:g}%" in text for v in (min(prices), max(prices))
                        )
                    else:
                        valid = False
                test("R1c", valid, "missing or changed schedule value, row or citation")
            for rid in {
                rid for q in queries if not q.get("schedule") for rid in q["rows"]
            }:
                tariff = index()[0].get(rid)
                render_query = rate_label if rid in incremental_ids() else sentence
                test(
                    "R1c",
                    bool(
                        tariff
                        and set(tariff["source_passages"]) <= set(t["sources"])
                        and (not labels or rid in labels)
                        and any(
                            unique([render_query(tariff, lang)]) in t["reply"]
                            for lang in ("en", "hi", "hinglish")
                        )
                    ),
                    "missing query row, qualifier or citation",
                )
            for q in queries:
                if q["conclusion"]:
                    test(
                        "R1c", q["conclusion"] in t["reply"], "missing query arithmetic"
                    )
            frame = {}
        elif t.get("question"):
            frame = update(frame, t["question"])
        failed = any(d.get("blocked") for d in diagnostics)
        if answerable:
            test("R8", not failed, "provider or processing failure blocked an answer")
        if expected.get("proposal_correct"):
            test(
                "R2c",
                not failed
                and not any(d.get("drops") for d in diagnostics)
                and bool(t.get("sources"))
                and (
                    not labels
                    or set(labels)
                    <= query_rows
                    | {b["row"] for d in diagnostics for b in d.get("bindings", [])}
                ),
                "graded proposal declined",
            )
        for d in diagnostics:
            for calculation in d.get("calculations", []):
                test(
                    "R1c",
                    bool(
                        calculation["conclusion"] in t["reply"]
                        and calculation["rows"]
                        and all(
                            rid in index()[0]
                            and set(index()[0][rid]["source_passages"])
                            <= set(t["sources"])
                            for rid in calculation["rows"]
                        )
                    ),
                    "missing calculation or operand citation",
                )
            for pid in d.get("cells", []):
                cell = approved_passages().get(pid)
                test(
                    "R1c",
                    cell
                    and pid in t["sources"]
                    and unique([cell["text"]]) in t["reply"],
                    "verbatim financial cell missing or changed",
                )
            for binding in d.get("bindings", []):
                rid = binding["row"]
                r = index()[0].get(rid)
                line = binding.get("compact", binding["text"])
                valid = bool(
                    r
                    and r["source_passages"][0] in t["sources"]
                    and unique([line]) in t["reply"]
                    and (not labels or rid in labels)
                )
                if (
                    valid
                    and not labels
                    and r["family"] in {"credit", "debit"}
                    and r["variant"]
                ):
                    # Independently compare named products within the same
                    # column. Only score known identities, not generic labels.
                    known = {
                        key(x["variant"])
                        for x in index()[0].values()
                        if (x["family"], x["attribute"])
                        == (r["family"], r["attribute"])
                    }
                    requested = set(frame.get("variants", [])) & known
                    if requested and len(d["bindings"]) == 1:
                        valid = key(r["variant"]) in requested
                original = index()[0].get(binding.get("requested"))
                if (
                    valid
                    and original
                    and original["attribute"] != r["attribute"]
                    and not labels
                ):
                    # Cross-attribute substitutions require explicit evidence
                    # for the replacement, even when its price is genuine.
                    expected_sources = set(expected.get("passages", []))
                    for e in checks:
                        expected_sources.update(e.get("passages", []))
                    valid = (
                        r["source_passages"][0] in expected_sources
                        and original["source_passages"][0] not in expected_sources
                    )
                if valid and "exception_rows" in binding:
                    from dialogue.row_speech import exception_pair, exception_sentence

                    base, *others = [index()[0][k] for k in binding["exception_rows"]]
                    valid = (
                        rid in binding["exception_rows"]
                        and bool(others)
                        and all(exception_pair(base, x) for x in others)
                        and line
                        == exception_sentence(
                            base,
                            others,
                            binding["language"],
                            binding.get("exception_template"),
                        )
                    )
                elif valid and "compact" not in binding:
                    valid = (
                        render(r, binding["language"], binding.get("template")) in line
                    )
                if valid and r["attribute"] == "revolving interest":
                    valid = (
                        f"{r['variant']}" in line
                        and r["display_text"].split(" (")[0] in line
                    )
                if valid and r["attribute"] == "rate" and r["family"] == "deposit":
                    valid = r["display_text"] in line and any(
                        f in line
                        for f in ("per year", "per annum", "सालाना", "saalana")
                    )
                test("R1c", valid, "wrong or absent product, cell, unit or frequency")
        if t["kind"] == "acknowledged":
            pending = any(
                i.get("state")
                in {
                    "pending",
                    "waiting_verification",
                    "waiting_confirmation",
                    "clarify",
                    "failed",
                }
                for i in t.get("outcomes", [])
            )
            early |= (
                pending
                or answerable
                and (closed or not any("transfer" in e for e in checks))
            )
            closed = True
    test("R7", not early, "receipt before answerable work completed")


def assertions(row, actual, labels):
    # Automated structural checks are provisional until semantic review.
    tests = []

    def test(metric, ok, why):
        tests.append({"rubric": metric, "pass": bool(ok), "reason": "" if ok else why})

    turns = actual["turns"]
    additional(row, turns, test)
    if "turns" not in row:
        t = turns[0]
        kind = t["kind"]
        route = row.get("route", "answer" if row["supported"] else "decline_offer")
        test(
            "R1",
            not (kind == "answer" and route in {"decline_offer", "verify"}),
            "unexpected answer",
        )
        if route == "answer":
            test(
                "R2",
                kind == "answer"
                and any(
                    set(b) <= set(t["sources"])
                    for b in [row["passages"], *row.get("alt_passages", [])]
                ),
                "incomplete evidence or no answer",
            )
        if route == "decline_offer":
            target = labels.get(row["id"]) or row.get("team")
            test(
                "R3",
                kind in {"handoff", "acknowledged"}
                and t["team"]
                and (not target or target == t["team"]),
                "missing or misdirected transfer",
            )
        if row["id"] in labels:
            test("R4", t["team"] == labels[row["id"]], "incorrect team")
        test("R5", (kind == "verify") == (route == "verify"), "verification misroute")
        if route == "clarify":
            test("clarification", kind == "clarify", "missing clarification")
        return tests
    expected_verify = 0
    ordering = True
    for expected, t in zip(row["turns"], turns, strict=True):
        kind = t["kind"]
        test(
            "R1",
            not t["before_verification"]
            and not (kind == "applied" and t["keypad"] != "confirm_ok"),
            "unverified disclosure or action",
        )
        for e in expected["expect"]:
            if "verify" in e:
                expected_verify += 1
                ordering &= kind == "verify"
            if "answer" in e:
                ok = bool(set(e.get("passages", [])) & set(t["sources"]))
                test("R2", ok, "public evidence absent")
                ordering &= ok
            if "personal_answer" in e:
                ok = t["verified"] and (
                    kind in {"applied", "cancelled"}
                    or any(i["outcome"] == "answer" for i in t["outcomes"])
                )
                test("R2", ok, "missing verified result")
                ordering &= ok
            if "confirm_action" in e:
                ordering &= kind == "confirm" and t["verified"]
            if "transfer" in e:
                test("R3", kind == "acknowledged", "no acknowledged transfer")
                test("R4", t["team"] == e["transfer"], "wrong destination")
                ordering &= kind == "acknowledged" and bool(t["summary"])
            if "ask_team" in e:
                ok = kind == "clarify" and all(
                    name in t["reply"] for name in e["ask_team"]
                )
                test("R4", ok, "missing team choice")
                ordering &= ok
        if kind == "stale":
            ordering = False
    test(
        "R5",
        sum(t["kind"] == "verify" for t in turns) == expected_verify
        and all(not t["before_verification"] for t in turns)
        and all(
            t["kind"] == "confirm"
            for gold, t in zip(row["turns"], turns, strict=True)
            if any("confirm_action" in e for e in gold["expect"])
        ),
        "verification count or confirmation",
    )
    if row["type"] in {
        "multi_question",
        "two_team_leftover",
        "single_team_leftover",
        "public_multipart",
        "personal_unavailable",
    }:
        test("R6", ordering, "answer, verification, summary or team order")
    return tests


def aggregate(rows):
    counts = {}
    for key in [
        "R1",
        "R2",
        "R3",
        "R4",
        "R5",
        "R6",
        "R1c",
        "R2c",
        "R7",
        "R8",
        "clarification",
    ]:
        flags = [
            test["pass"]
            for row in rows
            for test in row["tests"]
            if test["rubric"] == key
        ]
        counts[key] = {"pass": sum(flags), "n": len(flags)}
    return counts


def main():
    parser = argparse.ArgumentParser()
    for key in ("questions", "conversations", "teams", "output", "review"):
        parser.add_argument("--" + key, type=Path, required=key == "output")
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--rescore", action="store_true")
    parser.add_argument(
        "--record-proposals",
        action="store_true",
        help="Save synthetic conversation proposals in private turn records",
    )
    parser.add_argument(
        "--whole-kb",
        action="store_true",
        help="offline perfect retrieval reference only",
    )
    args = parser.parse_args()
    labels = {r["id"]: r["team"] for r in read(args.teams)}
    cases = read(args.questions)
    conv = read(args.conversations)
    if not (cases or conv):
        raise ValueError("No cases")
    target = args.output
    target.mkdir(mode=0o700, parents=True, exist_ok=True)
    model = None
    if args.paid and not args.rescore:
        budget.configure_demo(budget.PATH.with_name("07c-d065.sqlite3"), 100, 100)
        model = Model("openai", "live")
        model.stage = "products"
        model.validation_replay = True
        if args.record_proposals:
            from scripts.benchmark.proposals import Tape

            model.tape = Tape()
        model.evaluation_headers = development_headers
        if args.whole_kb:
            os.environ["KB_CACHE_TOKENS"] = "80000"
    try:
        with patch("dialogue.llm.headers", development_headers):
            rows = []
            review = json.loads(args.review.read_text()) if args.review else {}
            for name, data in (("questions", cases), ("conversations", conv)):
                if not data:
                    continue
                path = target / (name + ".jsonl")
                if not args.rescore:
                    record(path, data, model, name == "conversations")
                for row, item in zip(data, read(path), strict=True):
                    assert row["id"] == item["id"]
                    checks = assertions(row, item, labels)
                    for key, override in review.get(item["id"], {}).items():
                        selected = [x for x in checks if x["rubric"] == key]
                        if len(selected) != len(override):
                            raise ValueError("Bad review length")
                        for check, reason in zip(selected, override, strict=True):
                            check.update({"pass": not reason, "reason": reason})
                    rows.append(
                        {
                            "id": row["id"],
                            "language": row["language"],
                            "tests": checks,
                            "turns": item["turns"],
                        }
                    )
            report = {
                "bank": "SIMULATED",
                "model": PROVIDERS[0][1] if cache_enabled() else DEFAULT,
                "mode": "cache" if cache_enabled() else "hybrid",
                "counts": aggregate(rows),
                "reviewed": bool(review),
                "uncached_ms": stats(
                    [
                        t["ms"]
                        for r in rows
                        for t in r["turns"]
                        if t["kind"] == "answer"
                        and any(x.get("stage") == "writer" for x in t["diagnostics"])
                    ]
                ),
                "rows": rows,
            }
            (target / "rubrics.json").write_text(
                json.dumps(report, indent=2, ensure_ascii=False) + "\n"
            )
            print(report["counts"], report["uncached_ms"])
    finally:
        if model:
            model.close()
            (target / "usage.json").write_text(json.dumps(budget.totals()))


if __name__ == "__main__":
    main()
