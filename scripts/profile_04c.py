"""Delayed providers over the real loopback socket, disposable SIMULATED bank."""

import asyncio
import audioop
import json
import os
import socket
import time
from pathlib import Path

from websockets.asyncio.client import connect

from app import live
from scripts import smoke_speech
from scripts.eval_v2.replay import database
from scripts.speech_scores import stats
from voice.providers import Transcript
from voice.timing import mark

OUT = Path("bench/results-04c")
# 04b recorded LLM waits, 02b median commit lag. Residual attributed to
# synthetic setup backlog and TTS for stress testing, not a provider estimate.
DELAYS = [(1430, 2400), (1553, 2100), (1778, 1250), (1764, 1050)]


class Delayed:
    def __init__(self):
        self.turn = -1

    async def listen(self, chunks):
        self.turn += 1
        await asyncio.sleep(1.25)
        mark("asr_ready")
        async for _ in chunks:
            pass
        mark("commit")
        await asyncio.sleep(0.909 + DELAYS[self.turn][1] / 1000)
        yield Transcript("Temporarily block my debit card.", "en", True)

    def propose(self, turn, state):
        time.sleep(DELAYS[self.turn][0] / 1000)
        raise TimeoutError

    async def speak(self, text, language):
        if text.startswith("Verify"):
            await asyncio.sleep(2.4)
        mark("tts_byte")
        yield b"\x00\x10" * 1600


async def exchange(ws, frame, rows):
    row = {}
    ended = None

    async def send():
        nonlocal ended
        if isinstance(frame, dict):
            await ws.send(json.dumps(frame))
            return
        rows.append(row)
        for i in range(0, len(frame) + 32000, 3200):
            pcm = frame[i : i + 3200].ljust(3200, b"\0")
            if audioop.rms(pcm, 2) > 400:
                ended = time.monotonic()
            await ws.send(pcm)
            await asyncio.sleep(0.1)
        row["drain_ms"] = round((time.monotonic() - ended) * 1000)

    async def receive():
        view = None
        async for msg in ws:
            if isinstance(msg, bytes):
                if ended:
                    if view and audioop.rms(msg, 2) > 400:
                        row.setdefault(
                            "signal_ms", round((time.monotonic() - ended) * 1000)
                        )
                    row.setdefault(
                        "first_ms" if view else "ack_ms",
                        round((time.monotonic() - ended) * 1000),
                    )
                continue
            event = json.loads(msg)
            if event["type"] == "reply":
                view = event["view"]
                row["kind"] = view["kind"]
            elif event["type"] == "start":
                view = {"kind": "greet"}
            elif event["type"] == "done" and view:
                return view
        raise RuntimeError("No reply")

    async with asyncio.TaskGroup() as tasks:
        tasks.create_task(send())
        result = tasks.create_task(receive())
    return result.result()


async def replay(port, context):
    rows = context["rows"]
    async with connect(
        f"ws://127.0.0.1:{port}/call", origin=f"http://127.0.0.1:{port}"
    ) as ws:
        for _ in DELAYS:
            view = await exchange(ws, b"\x00\x10" * 32000 + bytes(9600), rows)
            assert view["kind"] == "verify"
            await exchange(ws, {"action": "cancel", "cursor": view["cursor"]}, rows)


def run(path, replay_fn=replay, *, paid=False, fake=None, timeout=300):
    streams = []
    models = []

    class Observed(live.Stream):
        def __init__(self, *args):
            super().__init__(*args)
            streams.append(self)
            if paid:
                models.append(self.call.session.provider)
            else:
                self.call.session.provider = fake
                self.call.session.cascade = True

    # Frozen 04c/04d instrumentation inspects pending rows from a second
    # connection in its disposable, single-caller database.
    live.demo_customer = lambda conn: conn.execute(
        "SELECT customer_id FROM keypad_credential ORDER BY cif LIMIT 1"
    ).fetchone()[0]
    live.Stream = Observed
    if not paid:
        fake = fake or Delayed()
        live.providers = lambda: (fake, fake)
    os.environ.update(
        SPEECH="openai" if paid else "local", DIALOGUE="openai" if paid else "rules"
    )
    smoke_speech.replay = replay_fn
    report = {
        "bank": "SIMULATED",
        "provider": "openai" if paid else "delayed fake",
        "rows": [],
    }
    with database() as (db, demo), socket.socket() as sock:
        os.environ["DATABASE_URL"] = db.info.dsn
        sock.bind(("127.0.0.1", 0))
        try:
            asyncio.run(
                smoke_speech.smoke(
                    sock,
                    {"rows": report["rows"], "db": db, "demo": demo, "report": report},
                    timeout=timeout,
                )
            )
            report["passed"] = True
        except Exception as exc:
            report.update(passed=False, error=type(exc).__name__)
            if not paid:
                raise
        finally:
            report["models"] = [sample for model in models for sample in model.samples]
            report["profiles"] = [p for s in streams for p in s.profiles]
            report["meaningful_ms"] = stats([r.get("first_ms") for r in report["rows"]])
            path.write_text(json.dumps(report, indent=2) + "\n")
            print(report["meaningful_ms"])
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    run(OUT / "delayed-after.json")
