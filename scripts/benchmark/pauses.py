"""Synthetic 100 ms frames, instant ASR. Detect clipped dispatch and lost prefixes."""

import asyncio
from types import SimpleNamespace

from app.live import Stream
from scripts.benchmark.speed import save
from voice.providers import Transcript

LOUD = b"\x00\x10" * 1600
SILENCE = bytes(3200)


async def probe(voiced, pause, partial=""):
    decoded, submitted = [], []

    class Phone:
        early_commit = True
        phase = "ready"
        session = SimpleNamespace(language="en")
        cursor = None

        async def listen(self, frames):
            heard = []
            async for frame in frames:
                heard.append(frame)
                if len(heard) == voiced and partial:
                    yield Transcript(partial, "en", False)
            decoded.append(heard)
            yield Transcript(
                "complete" if heard.count(LOUD) == voiced + 6 else "cut", "en", True
            )

        def step(self, cursor, action, text):
            submitted.append(text)
            return {"text": "Test.", "language": "en"}

        async def speak(self, *args):
            yield LOUD

        async def send_json(self, data):
            pass

        async def send_bytes(self, data):
            pass

    phone = Phone()
    stream = Stream(phone, phone, phone, phone)
    async with asyncio.TaskGroup() as stream.tasks:
        for frame in [LOUD] * voiced + [SILENCE] * pause + [LOUD] * 6 + [SILENCE] * 10:
            await stream.frame(frame)
            await asyncio.sleep(0.1)
    return {
        "voiced_ms": 100 * voiced,
        "unfinished": bool(partial),
        "pause_ms": pause * 100,
        "commits": len(decoded),
        "false_cut": submitted != ["complete"],
    }


async def main():
    rows = await asyncio.gather(
        *(
            probe(n, p, s)
            for n, s in [(3, ""), (7, ""), (12, ""), (12, "and")]
            for p in [1, 2, 3, 4, 5, 6, 7, 8, 10, 12]
        )
    )
    save("pauses.json", {"provider": "instant fake", "bank": "SIMULATED", "rows": rows})


if __name__ == "__main__":
    asyncio.run(main())
