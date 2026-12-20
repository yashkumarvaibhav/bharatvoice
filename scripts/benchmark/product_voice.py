"""D-054 product audio replay. Only categorical outcomes and times leave the process."""

import argparse
import asyncio
import audioop
import json
import time
from pathlib import Path
from unittest.mock import patch

from websockets.asyncio.client import connect

from dialogue import budget
from dialogue.llm import Model
from scripts.benchmark.grounded import OUT, configure, usage
from scripts.benchmark.multilingual import development_headers
from scripts.benchmark.products import read
from scripts.benchmark.socket import Fake
from scripts.callers import identify
from scripts.profile_04c import exchange, run
from scripts.speech_scores import stats
from voice.openai_speech import MiniSpeech

PLAN = {"en": [7, 10, 17], "hi": [5, 10, 15], "hinglish": [4, 7, 13]}
QUESTIONS = {r["id"]: r for r in read(Path("bench/eval-07b/grounded.jsonl"))}


async def listen(ws, audio, row, *, drain=False):
    frames = [
        audio[i : i + 3200].ljust(3200, b"\0") for i in range(0, len(audio), 3200)
    ]
    last = max(i for i, f in enumerate(frames) if audioop.rms(f, 2) > 400)
    ended = None

    async def send():
        nonlocal ended
        for i, frame in enumerate(frames + [bytes(3200)] * 15):
            if i == last:
                ended = time.monotonic()
            await ws.send(frame)
            await asyncio.sleep(0.1)

    async def receive():
        view = None
        until = 0
        async for message in ws:
            if isinstance(message, bytes):
                if ended:
                    ms = round((time.monotonic() - ended) * 1000)
                    if view:
                        until = max(until, time.monotonic()) + len(message) / 32000
                        row.setdefault("first_ms", ms)
                        if audioop.rms(message, 2) > 400:
                            row.setdefault("signal_ms", ms)
                    else:
                        row.setdefault("ack_ms", ms)
                continue
            event = json.loads(message)
            if event["type"] in {"stop", "ack"}:
                view = None
            if event["type"] == "reply":
                if ended:
                    view = event["view"]
                else:
                    row["early_reply"] = True
            if event["type"] == "done" and view:
                if drain:
                    pause = max(0, until - time.monotonic())
                    row["drain_ms"] = round(pause * 1000)
                    await asyncio.sleep(pause)
                return view
        raise RuntimeError("No reply")

    async with asyncio.timeout(80 if drain else 40), asyncio.TaskGroup() as tasks:
        tasks.create_task(send())
        reply = tasks.create_task(receive())
    return reply.result()


async def replay(port, ctx):
    report = ctx["report"]
    caller = MiniSpeech(capped=True, caller=True)
    paid = report["provider"] == "openai"
    if paid:
        report["initial_usage"] = budget.totals()
    try:
        for lang, ids in PLAN.items():
            async with connect(
                f"ws://127.0.0.1:{port}/call", origin=f"http://127.0.0.1:{port}"
            ) as ws:
                await identify(ws, ctx["db"], ctx["demo"])
                await exchange(
                    ws,
                    {"action": "greet", "value": "mix" if lang == "hinglish" else lang},
                    [],
                )
                for number in ids:
                    case = QUESTIONS[f"{lang}-{number:02}"]
                    audio = (
                        b"".join(
                            [p async for p in caller.speak(case["question"], lang)]
                        )
                        if paid
                        else b"\x00\x10" * 16000
                    )
                    row = {"id": case["id"], "language": lang}
                    report["rows"].append(row)
                    try:
                        view = await listen(ws, audio, row)
                        row["kind"] = view["kind"]
                        row["passages"] = [p["id"] for p in view["sources"]]
                        row["expected_evidence"] = set(case["passages"]) <= set(
                            row["passages"]
                        )
                        print(row, flush=True)
                        if view["kind"] in {"confirm", "verify"}:
                            break
                    except Exception as exc:  # noqa: BLE001 - never copy transcripts
                        row["error"] = type(exc).__name__
                        break
    finally:
        await caller.close()
        if paid:
            report["final_usage"] = budget.totals()
        report["answer_only_ms"] = stats(
            [row["first_ms"] for row in report["rows"] if row.get("kind") == "answer"]
        )
        report["expected_evidence_ms"] = stats(
            [row["first_ms"] for row in report["rows"] if row.get("expected_evidence")]
        )
        report["writes"] = (
            ctx["db"].execute("SELECT count(*) FROM card_write").fetchone()[0]
        )


def fake_replay(target):
    engine = Fake()
    engine.texts = iter(
        QUESTIONS[f"{lang}-{n:02}"]["question"]
        for lang, ids in PLAN.items()
        for n in ids
    )

    async def fake(port, ctx):
        ctx["report"]["provider"] = "delayed fake"
        await replay(port, ctx)

    def complete(model, stage, prompt, data, *args):
        if stage == "rewrite":
            return {
                "public": True,
                "subject": "RD",
                "aspect": "minimum monthly installment",
            }
        if "casa-p956" in {p[0] for p in data["rows_id_date_heading_text"]}:
            return {
                "parts": [{"id": "casa-p956", "text": "RD की न्यूनतम मासिक किस्त ₹100 है।"}]
            }
        return {"parts": []}

    # Use the live Model routing class with all provider I/O disabled.
    with (
        patch("app.live.providers", return_value=(engine, engine)),
        patch("dialogue.generation.completion", complete),
        patch.object(Model, "propose", return_value=None),
        patch.object(Model, "connect", side_effect=AssertionError),
    ):
        run(target, fake, paid=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if args.paid:
        target = OUT / "product-voice.json"
        if target.exists():
            raise SystemExit("Already sampled")
        configure()
        with patch("dialogue.llm.headers", development_headers):
            try:
                run(target, replay, paid=True)
            finally:
                usage()
    else:
        fake_replay(OUT / "product-fake.json")
