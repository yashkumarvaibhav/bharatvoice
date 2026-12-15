import asyncio
from time import monotonic
from types import SimpleNamespace

from app.live import Stream
from scripts.benchmark.waiting import sample
from voice.waiting import PHRASES, context, select


def test_reviewed_rotation_and_preemption():
    for lang, library in PHRASES.items():
        for kind, pair in library.items():
            first = select(lang, kind, None)
            assert first != select(lang, kind, first) and first in pair
    assert context("need an agent") == "transfer"
    assert context("my balance") == "verification"
    assert context("annual fee") == "product"
    assert asyncio.run(sample(True)) < 500


def test_second_phrase_and_paused_silence():
    class Phone:
        session = SimpleNamespace(language="hi")
        phase = "ready"

        def acknowledgement(self, lang, text):
            return text.encode()

        async def send_json(self, event):
            assert event["type"] == "ack"

        async def send_bytes(self, data):
            self.sent.append(data.decode())

    async def run():
        p = Phone()
        stream = Stream(p, p, p, p)
        stream.last_voice = monotonic() - 4
        stream.busy = True
        p.sent = []
        await stream.acknowledge(0)
        assert len(p.sent) == 2 and p.sent[-1] in PHRASES["hi"]["long"]
        for phase in ("verify", "confirm"):
            p.phase = phase
            await stream.acknowledge(0)
        assert len(p.sent) == 2

    asyncio.run(run())
