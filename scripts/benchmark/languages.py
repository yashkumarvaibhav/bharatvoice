"""10a SIMULATED regional evidence. Serial maximum reservations, no automatic retries."""

import argparse
import asyncio
import hashlib
import json
import os
import wave
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import psycopg

from app.languages import NAMES, REGIONAL
from app.live import product_writer
from control.local import LocalCall
from control.policy import Control
from dialogue import budget
from dialogue.answers import approved_passages, grounded_numbers
from dialogue.indic.catalogue import catalogue
from dialogue.indic.translation import NUMBER
from dialogue.indic_numbers import normalize
from kb.compact import check_index
from scripts.benchmark import grade_public
from scripts.benchmark.indic_journeys import JOURNEYS, journey
from scripts.benchmark.indic_public import CASES, PILOT
from scripts.benchmark.multilingual import development_headers
from scripts.benchmark.organiser_cases import bounded_grade
from scripts.eval_v2.replay import database
from scripts.speech_scores import distance, normalise
from voice import speech_usage
from voice.gnani import GnaniRecogniser, GnaniSynthesiser

STATE = Path.home() / ".local/state/bharatvoice/10a"
OUT = Path("bench/results-10a")
AUDIO = Path("bench/local-02d/10a")
SCOPE = "10a-languages"


def rows(stage):
    path = OUT / (stage + ".jsonl")
    return (
        {r["id"]: r for r in map(json.loads, path.read_text().splitlines())}
        if path.exists()
        else {}
    )


def append(stage, row):
    with (OUT / (stage + ".jsonl")).open("a") as f:
        print(json.dumps(row, ensure_ascii=False), file=f)
    print(row["id"], row.get("status", "complete"), row.get("nano", 0), flush=True)


def ledger():
    with budget.ledger() as db:
        return [
            dict(
                zip(
                    ("provider", "stage", "nano", "prompt", "completion"),
                    r,
                    strict=True,
                )
            )
            for r in db.execute(
                "SELECT provider,stage,cost,prompt,completion FROM charges ORDER BY rowid"
            )
        ]


def figures(text, k, sources):
    # Preserve percentages and allow only figures present in individual cited rows.
    normalized = normalize(text, k)
    return [
        n
        for n in NUMBER.findall(normalized)
        if not any(grounded_numbers(n, [s]) for s in sources)
    ]


def turn(db, demo, model, k, key, case):
    gloss, questions = case
    call = LocalCall(Control(db, os.urandom(32)), demo["customer_id"], k)
    call.session.provider = model
    call.session.cascade = True
    try:
        start = perf_counter()
        view = call.step(call.cursor, "turn", questions[k])
        ms = round(1000 * (perf_counter() - start), 2)
        assert (
            not call.proof
            and not view["protected_speech"]
            and view["bank"] == "SIMULATED"
        )
        sources = [approved_passages()[s["id"]] for s in view["sources"]]
        return {
            "id": key,
            "language": view["language"],
            "question": questions[k],
            "gloss": gloss,
            "kind": view["kind"],
            "ms": ms,
            "reply": view["text"],
            "sources": [s["id"] for s in sources],
            "wrong_figures": figures(view["text"], k, sources),
        }
    finally:
        call.close()


def execute(stage):
    done = rows(stage)
    dsn = os.environ["BV_KB_DSN"]
    with psycopg.connect(dsn) as kb:
        check_index(kb)
    model = product_writer(dsn)
    model.evaluation_headers = development_headers
    with database() as (db, demo):
        db.execute("CREATE TEMP TABLE initial AS SELECT * FROM card_controls")
        try:
            cases = (
                JOURNEYS
                if stage == "journeys"
                else {"pilot": PILOT}
                if stage == "pilot"
                else {f"kb{i:02}": v for i, v in enumerate(CASES, 1)}
            )
            for name, case in cases.items():
                for k in REGIONAL:
                    key = k + "-" + name
                    if key in done:
                        continue
                    db.execute("DELETE FROM card_controls")
                    db.execute("INSERT INTO card_controls SELECT * FROM initial")
                    model.samples.clear()
                    begin = len(ledger())
                    row = (
                        journey(db, demo, model, k, name)
                        if stage == "journeys"
                        else turn(db, demo, model, k, key, case)
                    )
                    charges = ledger()[begin:]
                    errors = [
                        {
                            key: s[key]
                            for key in ("stage", "status", "error_code", "rejections")
                            if key in s
                        }
                        for s in model.samples
                        if s.get("status") in ("budget", "error", "timeout")
                    ]
                    status = (
                        "unevaluated"
                        if any(s.get("status") == "budget" for s in errors)
                        else "completed"
                    )
                    append(
                        stage,
                        row
                        | {
                            "status": status,
                            "errors": errors,
                            "charges": charges,
                            "nano": sum(r["nano"] for r in charges),
                        },
                    )
                    if status == "unevaluated":
                        return
                    if any(r["prompt"] is None for r in charges):
                        print(
                            "Unsettled reservation retained. Inspect provider status before resuming."
                        )
                        return
        finally:
            model.close()


def judge():
    done = rows("judge")
    for key, row in (rows("pilot") | rows("public")).items():
        if key in done or row["status"] == "unevaluated":
            continue
        lang = NAMES[row["language"]]
        case = {"text": row["question"], "expected_answer_source": row["gloss"]}
        before = len(ledger())
        prompt = grade_public.PROMPT.replace(
            "English, Hindi and Hinglish are equally valid.",
            f"The reply must be in {lang}. Accept English product names.",
        )
        with patch.object(grade_public, "PROMPT", prompt):
            grade = bounded_grade(case, {"steps": [row]})
        charges = ledger()[before:]
        append(
            "judge",
            {
                "id": key,
                **grade,
                "charges": charges,
                "nano": sum(r["nano"] for r in charges),
            },
        )
        if "ungraded" in grade:
            return


async def speech():
    AUDIO.mkdir(parents=True, exist_ok=True)
    speech_usage.allowance.set((SCOPE, 300_000_000_000))
    for k in REGIONAL:
        if k in rows("speech"):
            continue

        def calls():
            return [r for r in speech_usage.usage()["calls"] if r["scope"] == SCOPE]

        start = len(calls())
        ref = catalogue("monthly", k, "Deposits")
        path = AUDIO / (k + ".wav")
        result = {"id": k, "reference": ref, "synthetic": True}
        try:
            pcm = b"".join([x async for x in GnaniSynthesiser().speak(ref, k)])
            with wave.open(str(path), "wb") as w:
                w.setparams((1, 2, 16000, 0, "NONE", "NONE"))
                w.writeframes(pcm)
            result.update(
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                seconds=len(pcm) / 32000,
            )

            async def frames(audio):
                yield audio

            final = [
                t
                async for t in GnaniRecogniser(max_bytes=len(pcm)).listen(frames(pcm))
                if t.final
            ][-1]
            words = normalise(ref)
            edits = distance(words, normalise(final.text))
            result.update(
                words=len(words),
                edits=edits,
                wer=edits / len(words),
                heard=final.text,
                detected=final.language,
            )
        except Exception as exc:  # noqa: BLE001 - only retain closed error type
            result.update(status=type(exc).__name__)
        charges = calls()[start:]
        append(
            "speech",
            result | {"charges": charges, "nano": sum(r["cost"] for r in charges)},
        )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["pilot", "public", "journeys", "judge", "speech"])
    p.add_argument("--max-usd", type=Decimal, required=True)
    p.add_argument("--paid", action="store_true", required=True)
    args = p.parse_args()
    stage = args.stage
    maximum = {"judge": Decimal("0.06"), "speech": Decimal(0)}.get(
        stage, Decimal("0.12")
    )
    if args.max_usd != maximum or os.getenv("CI"):
        p.error("Use the approved cumulative stage allowance outside CI")
    OUT.mkdir(exist_ok=True)
    if stage == "speech":
        asyncio.run(speech())
        return
    judge_mode = stage == "judge"
    cap = int(maximum * 100)
    budget.configure_demo(
        STATE / ("judge.sqlite3" if judge_mode else "writer.sqlite3"), cap, cap
    )
    if judge_mode:
        judge()
    else:
        os.environ.pop("META_MODEL_API_KEY", None)
        if stage != "pilot" and len(rows("pilot")) != 8:
            p.error("Complete pilot first")
        execute(stage)


if __name__ == "__main__":
    main()
