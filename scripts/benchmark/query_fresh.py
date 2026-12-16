"""SIMULATED 07m fixed-query replay or one capped, synthetic-only Luna run."""

import argparse
import hashlib
import json
import os
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from time import monotonic
from unittest.mock import patch

from app.live import product_writer
from control.local import LocalCall
from control.policy import Control
from dialogue import budget, cache_writer
from dialogue.queries import Book
from dialogue.query_executor import execute
from dialogue.row_speech import choose
from dialogue.tariffs import number
from kb.rate_table import publication
from scripts.benchmark import rubrics
from scripts.benchmark.compare_writers import FX, projection, totals
from scripts.eval_v2.replay import database
from scripts.speech_scores import stats
from voice.early import current_claim

CASES = Path("tests/fixtures/query-cases.jsonl")
CAP = 150_000_000
EXTRA = Path("tests/fixtures/expanded-calls.jsonl")
LEDGER = Path.home() / ".local/state/bharatvoice/07m-validation"


def fixed_wire(query):
    """Translate the unchanged 07k fixtures into the strict provider contract."""

    def item(m):
        conditions = []
        for k, (v, span) in (query["shared"] | m.get("fields", {})).items():
            value = {"identical": v} if k == "quantity" else v
            conditions.append({"name": k, "value": value, "evidence": span})
        if ref := m.get("ref") or query.get("ref"):
            if conditions:
                return {"revise": ref, "changes": conditions}
            return {
                "return_to_previous"
                if query["operation"] == "return_to_previous"
                else "retain": ref
            }
        return {"new": conditions}

    request = (
        {"compare": [item(m) for m in query["alternatives"]]}
        if query.get("alternatives")
        else item({})
    )
    return {"family": query["family"], "fact": query["fact"], "request": request}


def gold(book, t, lang):
    entry = book.resolve(t["query"], t["say"])
    book.save(entry)
    outcome = execute(entry, lang)
    values = {r["id"]: r["value"] for r in publication()["rows"]}
    assert (outcome.field or [values[k] for k in outcome.rows] or "absent") == t[
        "expected"
    ]
    if outcome.field:
        assert (
            outcome.reply.text.count("?") == 1
            and "₹" not in outcome.reply.text
            and "%" not in outcome.reply.text
        )
    else:
        assert outcome.reply.citations
    if t["calculation"] is not None:
        assert number(t["calculation"]) in outcome.conclusion
    if t["query"]["fact"] == "cheapest":
        index = t["expected"].index(min(t["expected"])) + 1
        assert (
            choose(lang, "option ", "विकल्प ", "Option ") + str(index)
            in outcome.conclusion
        )
    return entry, outcome


def flatten(entry):
    q = entry.query
    fields = {
        "family": q.family,
        "operation": q.operation,
        "fact": q.fact,
        "alternatives": len(entry.members),
    }
    for i, m in enumerate(entry.members):
        scope = q.alternatives[i] if q.alternatives else q
        if ref := scope.ref or q.ref:
            fields[f"ref.{i}"] = ref
            fields[f"retain.{i}"] = sorted(
                m.keys()
                - q.shared.keys()
                - (scope.fields.keys() if q.alternatives else set())
            )
        for k, v in m.items():
            if v != "missing":
                fields[f"{k}.{i}"] = v
    return fields


def grade(t, expected, actual, language):
    want, answer = gold(expected, t, language)
    got = next(reversed(actual.entries.values()), None) if actual.entries else None
    a = flatten(want)
    b = flatten(got) if got else {}
    errors = [k for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
    return answer, errors, sorted(a.keys() | b.keys())


def expanded_match(turn, view, heard, lang):
    import re

    from dialogue.spoken import local_sentence

    text = view["text"]
    required = turn["required"]
    if view["kind"] != turn["kind"] or not all(
        re.search(pattern, text, re.IGNORECASE) for pattern in required
    ):
        return False
    if turn["team"] and view["team"] != turn["team"]:
        return False
    if not set(turn["sources"]) <= {p["id"] for p in view["sources"]}:
        return False
    if heard and (len(heard) > 1 or not text.startswith(heard[0])):
        return False
    if view["kind"] == "verify" and (
        not heard or text.lower().find(required[0]) > text.lower().find(required[-1])
    ):
        return False
    if turn["category"] == "unavailable" and "%" in text:
        return False
    return (
        view["language"] == lang
        and local_sentence(text, lang)
        and "enquiry" not in text
    )


def resume_calls(cases, rows, prior, spent, field_n, misses):
    """Restore an immutable prefix, counting the entire cost of timed-out requests."""
    upper = sum(
        r["usage"]["nanodollars"]
        + r["usage"]["unreceipted_bound"]
        + r["usage"]["write_uncertainty"]
        for r in rows
    )
    if spent != prior + upper:
        raise RuntimeError("Unreconciled 07m checkpoint")
    completed = 0
    for i, case in enumerate(cases):
        if completed == len(rows):
            return cases[i:]
        book = Book()
        for n, t in enumerate(case["turns"], 1):
            if completed >= len(rows):
                raise RuntimeError("Checkpoint splits a call")
            r = rows[completed]
            if (r["case"], r["turn"]) != (case["id"], n):
                raise RuntimeError("Unexpected checkpoint order")
            if "query" in t:
                expected, _ = gold(book, t, case["language"])
                errors = r["query_errors"]
                # Every unexpected key is necessarily in the error list.
                keys = flatten(expected).keys() | set(errors)
                field_n.update(k.split(".")[0] for k in keys)
                misses.update(k.split(".")[0] for k in errors)
            completed += 1
    raise RuntimeError("Pass already complete")


def evaluate(paid, expanded=False):
    if paid and (os.getenv("CI") or os.getenv("GITHUB_ACTIONS")):
        raise RuntimeError("No paid CI")
    if (
        paid
        and hashlib.sha256(CASES.read_bytes()).hexdigest()
        != "d6b33a41f34b665d0350a0fb9db74b8c9d78f97d2d40ebd4c7ef732320f89982"
    ):
        raise RuntimeError("Paid smoke limited to frozen synthetic calls")
    cases = rubrics.read(CASES)
    if expanded:
        if (
            hashlib.sha256(EXTRA.read_bytes()).hexdigest()
            != "d13a8f0c03592040a05961f154a45ff0a5c44f5783e566c096be6f311701f6f8"
        ):
            raise RuntimeError("Expanded fixtures must be frozen")
        cases += rubrics.read(EXTRA)
    if paid and not expanded:
        raise RuntimeError("Only the final expanded pass remains")
    prior = 0
    size = sum(len(c["turns"]) for c in cases)
    model = product_writer(os.environ["BV_KB_DSN"])
    attempts = []
    rows = []
    field_n = Counter()
    misses = Counter()
    pilot = None
    with ExitStack() as stack:
        stack.callback(model.close)
        stack.enter_context(
            patch.dict(
                os.environ, {"BV_EVAL_KEY": "demo", "BV_STRUCTURED_QUERIES": "1"}
            )
        )
        for k in (
            "OPENAI_API_KEY",
            "META_MODEL_API_KEY",
            "OPENAI_API_KEY_DEMO",
            "BV_HOSTED",
        ):
            os.environ.pop(k, None)
        stack.enter_context(
            patch("kb.hybrid.embed", side_effect=RuntimeError("no embeddings"))
        )
        stack.enter_context(
            patch("dialogue.llm.Model.connect", side_effect=RuntimeError("writer only"))
        )
        db, demo = stack.enter_context(database())
        checkpoint = None
        if paid:
            rubrics.development_headers()
            model.evaluation_headers = rubrics.development_headers
            ledger = LEDGER / "charges.sqlite3"
            if (
                not ledger.is_file()
                or len((LEDGER / "receipts.jsonl").read_text().splitlines()) != 78
            ):
                raise RuntimeError("The prior 07m ledger and receipts are required")
            filename = "expanded.jsonl"
            budget.configure_demo(ledger, 15, 15)
            spent = sum(r[3] for r in budget.totals())
            prior = 60_284_015
            path = LEDGER / filename
            if path.exists():
                # Only recognized, complete call boundaries may be continued.
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if digest not in {
                    "be6978f83d848eb3dcaf945d83a45b3ff2457379ae917081b9bf6321f75fa757",
                    "fdbca382c59c249b8067c6e4f1bb3ec00168858b8495ad5d1d12ea7f61d95f1f",
                }:
                    raise RuntimeError("Unexpected or complete checkpoint")
                rows.extend(json.loads(line) for line in path.read_text().splitlines())
                cases = resume_calls(cases, rows, prior, spent, field_n, misses)
                attempts.extend(r["usage"] for r in rows)
                (LEDGER / f"expanded-resume-{digest}").touch(exist_ok=False)
                checkpoint = stack.enter_context(path.open("a"))
                pilot = totals(attempts)["upper_usd"] * size * 1.3 / len(rows)
            else:
                if spent != prior:
                    raise RuntimeError("Unexpected cumulative 07m ledger")
                checkpoint = stack.enter_context(path.open("x"))
        else:
            stack.enter_context(patch.object(budget, "reserve", return_value=1))
            stack.enter_context(patch.object(budget, "settle", return_value=0))
        prefix_size = len(attempts)
        real = cache_writer.receive

        def receive(model, provider, url, request, *args):
            assert (
                provider == "openai"
                and url == cache_writer.LUNA[2]
                and request["model"] == "gpt-6-luna"
                and request["reasoning_effort"] == "low"
            )
            if paid:
                return real(model, provider, url, request, *args)
            if "parts" in turn:
                return json.dumps({"parts": turn["parts"]}), {}
            return json.dumps(
                {
                    "parts": [
                        {
                            "question": turn["say"],
                            "type": "public",
                            "answer": fixed_wire(turn["query"]),
                        }
                    ]
                }
            ), {}

        stack.enter_context(patch.object(cache_writer, "receive", receive))
        for case in cases:
            call = LocalCall(
                Control(db, os.urandom(32)), demo["customer_id"], case["language"]
            )
            call.session.provider = model
            call.session.cascade = True
            expected = Book()
            try:
                for turn in case["turns"]:
                    index = len(model.samples)
                    actual = call.session.public_history.queries
                    serial = actual.serial
                    heard = []
                    marker = current_claim.set(
                        lambda text, *_, heard=heard: heard.append(text)
                    )
                    start = monotonic()
                    try:
                        view = call.step(call.cursor, "turn", turn["say"])
                    finally:
                        current_claim.reset(marker)
                    ms = round((monotonic() - start) * 1000)
                    samples = model.samples[index:]
                    writers = [d for d in samples if d["stage"] == "writer"]
                    attempts.extend(writers)
                    diag = next((d for d in samples if d["stage"] == "grounding"), {})
                    assert not any(
                        s["stage"] == "embedding" and s.get("prompt") for s in samples
                    )
                    extra = "parts" in turn
                    if extra:
                        correct = expanded_match(turn, view, heard, case["language"])
                        errors = []
                    else:
                        answer, errors, keys = grade(
                            turn,
                            expected,
                            actual if actual.serial > serial else Book(),
                            view.get("language", call.session.language),
                        )
                        field_n.update(k.split(".")[0] for k in keys)
                        misses.update(k.split(".")[0] for k in errors)
                        correct = (
                            view["kind"] == answer.reply.kind
                            and view["text"] == answer.reply.text
                            and {p["id"] for p in view["sources"]}
                            == {p["id"] for p in answer.reply.citations}
                            and (not heard or heard == [view["text"]])
                        )
                    usage = totals(writers) if paid else {}
                    row = {
                        "case": case["id"],
                        "turn": 1 if extra else expected.serial,
                        "query_errors": errors,
                        "observed": diag.get("queries", []),
                        "expected_question": "" if extra else answer.field,
                        "expected_rows": [] if extra else answer.rows,
                        "validation_errors": [
                            w["query_error"] for w in writers if "query_error" in w
                        ],
                        "fallback_reason": diag.get("fallback_reason"),
                        "resolved": actual.projection()[-1]
                        if actual.serial > serial
                        else None,
                        "language": view["language"],
                        "correct": correct,
                        "kind": view["kind"],
                        "opening": bool(heard),
                        "ms": ms,
                        "provider": diag.get("answered_by"),
                        "recovery": diag.get("recovery"),
                        "status": [w["status"] for w in writers],
                        "errors": [
                            w.get("error_code") for w in writers if w["status"] != "ok"
                        ],
                        "usage": usage,
                    }
                    if extra:
                        row["category"] = turn["category"]
                        row["sources"] = [p["id"] for p in view["sources"]]
                        row["team"] = view["team"]
                        row["query_errors"] = None
                    # Only public, validated openings for synthetic requests.
                    # No bank reply, verification prompt or raw model body.
                    row["public_openings"] = heard
                    rows.append(row)
                    if checkpoint:
                        print(json.dumps(row), file=checkpoint, flush=True)
                    if not paid:
                        assert correct and not errors and 1 <= len(writers) <= 2, row
                    if paid and len(rows) <= 5:
                        pilot = totals(attempts)["upper_usd"] * size * 1.3 / len(rows)
                    # Forecast includes retries. The ledger independently
                    # reserves cold input, schema and maximum output every time.
                    stopped = paid and (
                        pilot is None
                        or any(
                            w["status"]
                            in (400, 401, 403, 404, 429, "budget", "ConnectError")
                            for w in writers
                        )
                        or sum(not w.get("prompt") for w in attempts[prefix_size:]) >= 3
                    )
                    if stopped:
                        break
            finally:
                call.close()
            if stopped:
                break
        reserved = sum(r[3] for r in budget.totals()) if paid else 0
        assert reserved <= CAP
        n = len(rows)
        return {
            "bank": "SIMULATED",
            "paid": paid,
            "cases": len({r["case"] for r in rows}),
            "turns": n,
            "planned": size,
            "query_correct": sum(r["query_errors"] == [] for r in rows),
            "fields": {k: [v - misses[k], v] for k, v in sorted(field_n.items())},
            "final_correct": sum(r["correct"] for r in rows),
            "clarifications": sum(r["kind"] == "clarify" for r in rows),
            "necessary": sum(
                r["kind"] == "clarify" and bool(r["expected_question"]) and r["correct"]
                for r in rows
            ),
            "wrong_question": sum(
                r["kind"] == "clarify"
                and bool(r["expected_question"])
                and not r["correct"]
                for r in rows
            ),
            "unnecessary": sum(
                r["kind"] == "clarify" and not r["expected_question"] for r in rows
            ),
            "openings": sum(r["opening"] for r in rows),
            "latency_ms": stats([r["ms"] for r in rows]),
            "usage": totals(attempts) if paid else {},
            "pilot_plus_30_usd": pilot,
            "prior_usd": prior / 1e9,
            "upper_usd": (reserved - prior) / 1e9,
            "cumulative_usd": reserved / 1e9,
            "remaining_usd": (CAP - reserved) / 1e9,
            "upper_inr_turn": (reserved - prior) / 1e9 * FX / n,
            "projected_inr_min": projection((reserved - prior) / 1e9 / n)
            if reserved
            else None,
            "results": rows,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--expanded", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.paid, args.expanded), indent=2))
