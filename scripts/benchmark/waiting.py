"""Measure answer preemption with fixed local synthesis and a simulated slow lookup."""

import asyncio
import json
from statistics import median
from time import monotonic
from types import SimpleNamespace

from app.live import Stream


async def sample(enabled):
    events = []

    class Phone:
        phase = "answer"
        session = SimpleNamespace(language="en")

        def acknowledgement(self, language, text):
            return bytes(48000) if enabled else None

        async def send_json(self, event):
            events.append(event["type"])

        async def send_bytes(self, data):
            events.append("answer" if any(data) else "filler")

        async def speak(self, text, language):
            await asyncio.sleep(0.03)
            yield b"\x10" * 3200

    p = Phone()
    stream = Stream(p, p, p, p)
    async with asyncio.TaskGroup() as stream.tasks:
        stream.busy = True
        stream.last_voice = monotonic() - 1.4
        stream.ack = stream.tasks.create_task(stream.acknowledge(0))
        await asyncio.sleep(0.005)
        start = monotonic()
        await stream.reply(
            {"kind": "answer", "language": "en", "text": "Test.", "sources": [{}]},
            stream.last_voice,
        )
        await stream.output
        elapsed = round((monotonic() - start) * 1000, 3)
    assert events == (["ack", "filler"] if enabled else []) + [
        "stop",
        "reply",
        "answer",
        "done",
    ]
    return elapsed


async def measure():
    records = {k: [] for k in ("off", "on")}
    for i in range(10):
        for name in ["off", "on"] if i % 2 else ["on", "off"]:
            records[name].append(await sample(name == "on"))
    return {
        "bank": "SIMULATED",
        "tts_ms": 30,
        "ack_pcm_ms": 1500,
        "decision_to_pcm_ms": records,
        "median_ms": {k: median(v) for k, v in records.items()},
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(measure()), indent=2))
