"""Local live WebSockets with stock audio, deterministic ASR and no external model."""

import asyncio
import json
import time

from websockets.asyncio.client import connect

from scripts.benchmark import OUT
from scripts.callers import identify
from scripts.profile_04c import exchange, run
from scripts.socket_04c import Fake
from voice.offline import Stock
from voice.providers import Transcript


class Local(Fake):
    async def listen(self, chunks):
        async for _ in chunks:
            pass
        yield Transcript("What is my savings account balance?", "en", True)

    speak = Stock.speak


async def wave(port, width, ctx):
    ready = asyncio.Barrier(width)

    async def call(index):
        origin = f"http://127.0.0.1:{port}"
        start = time.monotonic()
        async with connect(f"ws://127.0.0.1:{port}/call", origin=origin) as ws:
            await identify(ws, ctx["db"], ctx["demo"])
            await ws.send(json.dumps({"action": "greet", "value": "en"}))
            while not isinstance(await ws.recv(), bytes):
                pass
            greet = round((time.monotonic() - start) * 1000, 2)
            await ready.wait()
            onset = time.monotonic()
            loud = b"\x00\x10" * 1600
            await ws.send(loud)
            async for msg in ws:
                if isinstance(msg, str) and json.loads(msg)["type"] == "stop":
                    break
            stop = round((time.monotonic() - onset) * 1000, 2)
            await asyncio.sleep(max(0, 0.1 - stop / 1000))
            rows = []
            view = await exchange(ws, loud * 10, rows)
            return rows[0] | {
                "wave": width,
                "slot": index,
                "greeting_ms": greet,
                "barge_ms": stop,
                "recovered": view["kind"] == "verify" and "₹" not in view["text"],
            }

    ctx["rows"].extend(await asyncio.gather(*(call(i) for i in range(width))))


async def replay(port, ctx):
    ctx["report"]["provider"] = "fixed ASR, eSpeak NG, model offline"
    for n in (3, 5, 1):
        await wave(port, n, ctx)
    ctx["report"]["writes"] = (
        ctx["db"].execute("SELECT count(*) FROM card_write").fetchone()[0]
    )


if __name__ == "__main__":
    run(OUT / "load.json", replay, fake=Local())
