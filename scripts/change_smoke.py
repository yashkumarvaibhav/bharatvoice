"""J3 replacement over the 02b socket harness. Synthetic speech, SIMULATED banking."""

import argparse
import asyncio
import audioop
import json
import os
import socket
import time
from pathlib import Path

from websockets.asyncio.client import connect

from app import live
from dialogue import budget
from scripts import smoke_speech
from scripts.callers import identify
from scripts.eval_v2.replay import database, state
from scripts.integration import sandbox
from voice.offline import Stock
from voice.openai_speech import MiniSpeech
from voice.providers import Transcript

TURNS = (
    "Temporarily block my debit card.",
    "Turn off online payments only, keep ATM withdrawals active.",
)
ROOT = Path("bench/results-04b")


class Fake:
    def __init__(self):
        self.turns = iter(TURNS)
        self.samples = []

    def propose(self, turn, state):
        raise TimeoutError

    async def listen(self, chunks):
        async for _ in chunks:
            pass
        await asyncio.sleep(0.34)
        yield Transcript(next(self.turns), "en", True)

    async def speak(self, text, language):
        yield bytes(3200)


async def exchange(ws, step, frame, report):
    ended = None
    if isinstance(frame, bytes):
        for i in range(0, len(frame) + 32000, 3200):
            pcm = frame[i : i + 3200].ljust(3200, b"\0")
            if audioop.rms(pcm, 2) > 400:
                ended = time.monotonic()
            await ws.send(pcm)
            await asyncio.sleep(0.1)
    else:
        await ws.send(json.dumps(frame))
    view = None
    row = {"expected": step, "audio_bytes": 0}
    report["events"].append(row)
    while True:
        msg = await ws.recv()
        if isinstance(msg, bytes):
            if view is not None:
                if ended and not row["audio_bytes"]:
                    row["first_ms"] = round((time.monotonic() - ended) * 1000)
                row["audio_bytes"] += len(msg)
            elif ended:
                row.setdefault("ack_ms", round((time.monotonic() - ended) * 1000))
            continue
        event = json.loads(msg)
        if event["type"] == "start":
            view = {"kind": "greet"}
        if event["type"] == "reply":
            view = event["view"]
        if event["type"] == "done" and view:
            row["kind"] = view["kind"]
            assert row["audio_bytes"] and view["kind"] == step
            return view.get("cursor")


async def run(port, context):
    db, demo, report = context
    caller = (
        MiniSpeech(capped=True, caller=True)
        if report["provider"] == "openai"
        else Stock()
    )

    async def speak(text):
        try:
            return b"".join([chunk async for chunk in caller.speak(text, "en")])
        finally:
            if isinstance(caller, MiniSpeech):
                await caller.close()

    async with connect(
        f"ws://127.0.0.1:{port}/call", origin=f"http://127.0.0.1:{port}"
    ) as ws:
        await identify(ws, db, demo)
        await exchange(ws, "greet", {"action": "greet", "value": "en"}, report)
        cursor = await exchange(ws, "verify", await speak(TURNS[0]), report)
        cursor = await exchange(
            ws,
            "confirm",
            {"action": "verify", "value": demo["code"], "cursor": cursor},
            report,
        )

        def pending():
            return db.execute("SELECT request_id,action FROM pending_action").fetchone()

        old = pending()
        assert old and old[1] == "temporary_block"
        await exchange(ws, "cancelled", {"action": "cancel", "cursor": cursor}, report)
        assert not pending() and not db.execute("SELECT 1 FROM card_write").fetchone()
        cursor = await exchange(ws, "confirm", await speak(TURNS[1]), report)
        new = pending()
        assert new and new[0] != old[0] and new[1] == "disable_ecom"
        report["fresh"] = True
        await exchange(ws, "applied", {"action": "confirm", "cursor": cursor}, report)
        report["writes"] = [r[0] for r in db.execute("SELECT action FROM card_write")]
        report["after"] = state(db, demo["customer_id"])
        assert report["writes"] == ["disable_ecom"]
        assert report["after"] == report["before"] | {"ecom": False}


def main(paid):
    report = {
        "bank": "SIMULATED",
        "provider": "openai" if paid else "fake",
        "events": [],
        "caller": "tts-1 alloy" if paid else "eSpeak NG",
    }
    if paid:
        budget.reserve("openai", "journey", 0, limit=2)
        os.environ.update(SPEECH="openai", DIALOGUE="openai")
    else:
        fake = Fake()
        live.providers = lambda: (fake, fake)
        os.environ["DIALOGUE"] = "rules"
    original = live.open_call
    providers = []

    def observe(key, caller_key):
        call = original(key, caller_key)
        if not paid:
            call.session.provider = fake
        providers.append(call.session.provider)
        return call

    live.open_call = observe
    ROOT.mkdir(exist_ok=True)
    smoke_speech.replay = run
    with database() as (base, _):
        os.environ["DATABASE_URL"] = base.info.dsn
        with sandbox() as (db, demos), socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            demo = demos[0]
            db.execute(
                "UPDATE card_controls SET block_state='UNBLOCKED',ecom=true,atm=true,pos=true"
            )
            report["before"] = state(db, demo["customer_id"])
            try:
                asyncio.run(smoke_speech.smoke(sock, (db, demo, report), timeout=100))
                report["passed"] = True
            except Exception as exc:  # noqa: BLE001 - redact socket diagnostics
                report.update(passed=False, error=type(exc).__name__)
            report["after"] = state(db, demo["customer_id"])
            report["writes"] = [
                r[0] for r in db.execute("SELECT action FROM card_write")
            ]
            report["llm"] = [s for provider in providers for s in provider.samples]
    attempt = (
        next((row[2] for row in budget.totals() if row[1] == "journey"), 0)
        if paid
        else 0
    )
    path = ROOT / f"socket-{attempt}.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(path.read_text())
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    main(parser.parse_args().paid)
