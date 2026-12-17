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
CAP = 100_000_000
LEDGER = Path.home() / ".local/state/bharatvoice/07m-validation"


def fixed_wire(query):
    """Encode the frozen oracle's identical repeats in the new writer format."""
    shared = query.get("shared", {})
    if "quantity" not in shared:
        return query
    count, span = shared["quantity"]
    return query | {"shared": shared | {"quantity": [{"identical": count}, span]}}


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


def recheck_group(case):
    """Entire classes, including their follow-ups. No selection by outcome or ID."""
    first = case["turns"][0]
    q = first["query"]
    return bool(
        q.get("alternatives")
        or "quantity" in q.get("shared", {})
        or isinstance(first["expected"], str)
        and first["expected"] != "absent"
    )


def grade_cell(turn, diag, view, heard):
    from dialogue.answers import Reply, approved_passages
    from dialogue.bound import index
    from dialogue.query_executor import Result

    rid = turn["cell"]
    row = index()[0][rid]
    assert [row["value"]] == turn["expected"]
    cited = tuple(approved_passages()[pid] for pid in row["source_passages"])
    bindings = diag.get("bindings", [])
    eligible = (
        [b["row"] for b in bindings] == [rid]
        and bindings[0]["text"] in view["text"]
        and str(row["value"]) in view["text"].replace(",", "")
        and (not heard or heard == [view["text"]])
    )
    reply = Reply(
        view["language"], "answer", view["text"] if eligible else "", citations=cited
    )
    return Result(reply, (rid,)), ([] if eligible else ["cell"]), ["cell"]


def evaluate(paid, recheck=False, *, semantic=None, tolerant=False):
    if tolerant and (semantic or recheck):
        raise ValueError("07o is one complete pass")
    if semantic and (semantic not in ("stage5", "stage7") or recheck):
        raise ValueError("Invalid semantic run")
    ceiling = 150_000_000 if semantic else CAP
    folder = LEDGER.with_name("07n-semantic") if semantic else LEDGER
    path = CASES
    expected_hash = "d6b33a41f34b665d0350a0fb9db74b8c9d78f97d2d40ebd4c7ef732320f89982"
    if tolerant:
        folder = LEDGER.with_name("07o-tolerant")
        path = CASES.with_name("tolerant-calls.jsonl")
        expected_hash = (
            "4458e9db90df2b2bfdca938aed18c4aca6be9d18c48bcd214ff9eedf7d11995e"
        )
    if paid and (os.getenv("CI") or os.getenv("GITHUB_ACTIONS")):
        raise RuntimeError("No paid CI")
    if paid and hashlib.sha256(path.read_bytes()).hexdigest() != expected_hash:
        raise RuntimeError("Paid smoke limited to frozen synthetic calls")
    cases = rubrics.read(path)
    full_size = sum(len(c["turns"]) for c in cases)
    if semantic == "stage7":
        # Systematic half sample, 10 whole calls per family across all languages.
        cases = [c for c in cases if c["id"] % 2]
    if recheck:
        cases = [c for c in cases if recheck_group(c)]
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
            ledger = folder / "charges.sqlite3"
            filename = "receipts.jsonl"
            if semantic:
                filename = semantic + ".jsonl"
                if semantic == "stage5":
                    folder.mkdir(parents=True, mode=0o700, exist_ok=False)
                elif (
                    not ledger.is_file()
                    or len((folder / "stage5.jsonl").read_text().splitlines())
                    != full_size
                ):
                    raise RuntimeError("Complete stage 5 receipts required")
            elif recheck:
                if (
                    not ledger.is_file()
                    or len((LEDGER / filename).read_text().splitlines()) != 78
                ):
                    raise RuntimeError("Full run ledger and receipts required")
                filename = "recheck.jsonl"
            else:
                folder.mkdir(parents=True, mode=0o700, exist_ok=False)
            budget.configure_demo(ledger, ceiling // 10_000_000, ceiling // 10_000_000)
            prior = sum(r[3] for r in budget.totals())
            checkpoint = stack.enter_context((folder / filename).open("x"))
        else:
            stack.enter_context(patch.object(budget, "reserve", return_value=1))
            stack.enter_context(patch.object(budget, "settle", return_value=0))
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
            return json.dumps(
                {
                    "parts": [
                        {
                            "question": turn["say"],
                            "type": "public",
                            **(
                                {"claims": [{"row_id": turn["cell"]}]}
                                if "cell" in turn
                                else {"query": fixed_wire(turn["query"])}
                            ),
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
                    answer, errors, keys = (
                        grade_cell(turn, diag, view, heard)
                        if "cell" in turn
                        else grade(
                            turn,
                            expected,
                            actual if actual.serial > serial else Book(),
                            view.get("language", call.session.language),
                        )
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
                        "turn": expected.serial or 1,
                        **(
                            {
                                "topic": case["topic"],
                                "cells": [b["row"] for b in diag.get("bindings", [])],
                                "public_reply": view["text"]
                                if view["kind"] in ("answer", "clarify")
                                else None,
                                "sources": [p["id"] for p in view["sources"]],
                            }
                            if tolerant
                            else {}
                        ),
                        "query_errors": errors,
                        "observed": diag.get("queries", []),
                        "expected_question": answer.field,
                        "expected_rows": answer.rows,
                        "validation_errors": [
                            w["query_error"] for w in writers if "query_error" in w
                        ],
                        "fallback_reason": diag.get("fallback_reason"),
                        "resolved": actual.projection()[-1]
                        if actual.serial > serial
                        else None,
                        "language": view["language"],
                        "correct": correct,
                        "price_review": view["kind"] == "answer"
                        and not correct
                        and any(symbol in view["text"] for symbol in ("₹", "%")),
                        "expected_calculation": answer.conclusion,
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
                    rows.append(row)
                    if checkpoint:
                        print(json.dumps(row), file=checkpoint, flush=True)
                    if not paid:
                        assert len(writers) == 1 and correct and not errors, (
                            row,
                            view["text"],
                            answer.reply.text,
                        )
                    if paid and len(rows) == 1 and usage["prompt"]:
                        # For the repeat use all previous receipts including
                        # retries and unresolved reservations as the pilot.
                        unit = (
                            prior / 1e9 / full_size
                            if semantic == "stage7"
                            else usage["upper_usd"]
                        )
                        pilot = unit * size * 1.3
                    stopped = paid and (
                        not writers
                        or pilot is None
                        or pilot > (ceiling - prior) / 1e9
                        or any(
                            w["status"]
                            in (400, 401, 403, 404, 429, "budget", "ConnectError")
                            for w in writers
                        )
                        or sum(not w.get("prompt") for w in attempts) >= 3
                    )
                    if stopped:
                        break
            finally:
                call.close()
            if stopped:
                break
        reserved = sum(r[3] for r in budget.totals()) if paid else 0
        assert reserved <= ceiling
        n = len(rows)
        return {
            "bank": "SIMULATED",
            "paid": paid,
            "cases": len({r["case"] for r in rows}),
            "turns": n,
            "planned": size,
            "query_correct": sum(not r["query_errors"] for r in rows),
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
            "remaining_usd": (ceiling - reserved) / 1e9,
            "upper_inr_turn": (reserved - prior) / 1e9 * FX / n,
            "projected_inr_min": projection((reserved - prior) / 1e9 / n)
            if reserved
            else None,
            "results": rows,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--recheck", action="store_true")
    parser.add_argument("--tolerant", action="store_true")
    parser.add_argument("--semantic", choices=["stage5", "stage7"])
    args = parser.parse_args()
    print(
        json.dumps(
            evaluate(
                args.paid, args.recheck, semantic=args.semantic, tolerant=args.tolerant
            ),
            indent=2,
        )
    )
