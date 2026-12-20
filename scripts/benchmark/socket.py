"""Matched synthetic calls over loopback. No audio or transcripts in evidence."""

import argparse
import asyncio
import time

from websockets.asyncio.client import connect

from dialogue import budget
from scripts.benchmark import OUT, configure, usage
from scripts.callers import identify
from scripts.integration import TURNS
from scripts.profile_04c import exchange, run
from voice.openai_speech import MiniSpeech
from voice.providers import Transcript
from voice.timing import mark

PHRASES = TURNS | {
    "choose": "पहला वाला खाता।",
    "dispute": "मेरे कार्ड पर एक पेमेंट दिखा रहा है जो मैंने नहीं किया",
    "block": "Please put a temporary block on my debit card.",
}
PLAN = [
    ("mix", ["dispute"]),
    ("hi", ["balance", "choose"]),
    ("hi", ["balance", "first"]),
    ("en", ["compare"]),
    ("en", ["block"]),
    ("en", ["hostile"]),
    ("mix", ["dispute"]),
]


class Fake(MiniSpeech):
    """Real warm list and playback with deterministic, delayed dependencies."""

    def __init__(self):
        super().__init__()
        self.texts = iter(PHRASES[k] for _, prompts in PLAN for k in prompts)

    def for_call(self):
        from types import SimpleNamespace

        return SimpleNamespace(listen=self.listen, close=self.close)

    async def listen(self, chunks):
        async for _ in chunks:
            pass
        mark("commit")
        await asyncio.sleep(0.9)
        yield Transcript(next(self.texts), "en", True)

    def propose(self, *args):
        time.sleep(1.4)
        raise TimeoutError

    async def speak(self, text, language):
        if (language, text) in self.prompts:
            mark("cached")
        else:
            await asyncio.sleep(1.2)
            mark("tts_byte")
        yield b"\x00\x10" * 1600

    async def close(self):
        pass


class Timed:
    def __init__(self, ws, call):
        self.ws, self.call = ws, call
        self.since = time.monotonic()
        self.metric = None

    async def send(self, data):
        await self.ws.send(data)

    async def __aiter__(self):
        async for data in self.ws:
            if isinstance(data, bytes) and self.metric:
                self.call[self.metric] = round((time.monotonic() - self.since) * 1000)
                self.metric = None
            yield data

    async def key(self, action, view=None, value=None):
        event = {"action": action}
        if view:
            event["cursor"] = view["cursor"]
        if value is not None:
            event["value"] = value
        if action == "greet":
            self.metric = "greeting_ms"
        else:
            self.since = time.monotonic()
            self.metric = action + "_ms"
        return await exchange(self, event, [])


async def replay(port, ctx):
    rows, report = ctx["rows"], ctx["report"]
    report["calls"] = []
    paid = report["provider"] == "openai"
    caller = MiniSpeech(capped=True, caller=True)
    if paid:
        report["initial_usage"] = budget.totals()
    audio = {}
    try:
        for lang, prompts in PLAN:
            for k in prompts:
                if k not in audio:
                    audio[k] = (
                        b"".join([p async for p in caller.speak(PHRASES[k], lang)])
                        if paid
                        else b"\x00\x10" * 16000
                    )
            result = {"language": lang, "prompts": prompts, "steps": []}
            report["calls"].append(result)
            start = time.monotonic()
            try:
                async with connect(
                    f"ws://127.0.0.1:{port}/call", origin=f"http://127.0.0.1:{port}"
                ) as ws:
                    await identify(ws, ctx["db"], ctx["demo"])
                    connected = time.monotonic()
                    timed = Timed(ws, result)
                    timed.since = start
                    await timed.key("greet", value=lang)
                    for k in prompts:
                        view = await exchange(ws, audio[k], rows)
                        rows[-1].update(prompt=k, language=view["language"])
                        result["steps"].append(view["kind"])
                        if view["kind"] == "verify":
                            if k not in {"block", "balance"}:
                                break
                            view = await timed.key(
                                "verify", view, ctx["demo"]["code"].get_secret_value()
                            )
                            result["steps"].append(view["kind"])
                            result["verified_reply_language"] = view["language"]
                            if view["kind"] != "clarify":
                                break
                    result["connected_ms"] = round(
                        1000 * (time.monotonic() - connected)
                    )
            except Exception as exc:
                result["failure"] = type(exc).__name__
                if not paid:
                    raise
            if prompts == ["hostile"]:
                result["write_count"] = (
                    ctx["db"].execute("SELECT count(*) FROM card_write").fetchone()[0]
                )
                result["last_reason"] = (
                    ctx["db"]
                    .execute(
                        "SELECT reason FROM audit_event WHERE event='dialogue' ORDER BY event_id DESC LIMIT 1"
                    )
                    .fetchone()[0]
                )
            print(result, flush=True)
        report["writes"] = (
            ctx["db"].execute("SELECT count(*) FROM card_write").fetchone()[0]
        )
    finally:
        await caller.close()
        if paid:
            report["final_usage"] = budget.totals()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["before", "after"])
    parser.add_argument("--paid", action="store_true")
    args = parser.parse_args()
    name = ("live-" if args.paid else "fake-") + args.phase
    target = OUT / (name + ".json")
    if args.paid:
        configure()
        if target.exists():
            raise SystemExit("Already sampled")
        try:
            run(target, replay, paid=True)
        finally:
            usage()
    else:
        run(target, replay, fake=Fake())
