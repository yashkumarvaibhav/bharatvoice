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


def test_gnani_fillers_only_reviewed_clips_and_persistent_reuse(monkeypatch, tmp_path):
    import pytest

    from voice import routing, speech_usage
    from voice.waiting import library

    monkeypatch.setattr(speech_usage, "PATH", tmp_path / "ledger")
    pairs = {(lang, text) for lang in PHRASES for text in library(lang)}
    calls = []
    bad = ("en", library("en")[0])
    active = peak = 0

    async def render(self, text, lang):
        nonlocal active, peak
        calls.append((lang, text))
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0)
        active -= 1
        yield b"ab"
        if (lang, text) == bad:
            raise TimeoutError
        yield b"cd"

    def forbidden(*args):
        pytest.fail("unexpected fallback")

    monkeypatch.setattr(routing.GnaniSynthesiser, "speak", render)
    monkeypatch.setattr(routing.Stock, "speak", forbidden)
    monkeypatch.setattr(routing.DemoMiniSpeech, "speak", forbidden)
    router = routing.providers()[1]
    asyncio.run(router.warm_fillers())
    assert 1 < peak <= 3
    assert set(calls) == pairs and len(calls) == len(pairs)
    assert router.acknowledgement(*bad) is None
    assert router.acknowledgement("hi", "arbitrary") is None
    calls.clear()
    restarted = routing.providers()[1]
    asyncio.run(restarted.warm_fillers(cache_only=True))
    assert not calls and restarted.clips == router.clips
    asyncio.run(restarted.warm_fillers())
    assert calls == [bad]
    assert all(restarted.acknowledgement(*k) == b"abcd" for k in pairs - {bad})
    calls.clear()
    monkeypatch.setitem(routing.VOICES, "hi", ("changed", "voice", "hi-IN"))
    asyncio.run(routing.RoutedSynthesiser({"hi": "gnani"}).warm_fillers())
    assert set(calls) == {k for k in pairs if k[0] == "hi"}


def test_backpressured_cue_cannot_follow_streamed_claim():
    class Phone:
        phase = "answer"
        session = SimpleNamespace(language="en")

        def acknowledgement(self, language, text):
            return b"cue"

        async def send_json(self, event):
            if event["type"] == "ack":
                header.set()
                try:
                    await asyncio.Future()
                except asyncio.CancelledError:
                    # Simulate a transport which finished despite cancellation.
                    await sent.wait()

        async def send_bytes(self, data):
            audio.append(data)
            sent.set()

        async def speak(self, text, language):
            yield b"claim"

    audio = []
    header, sent = asyncio.Event(), asyncio.Event()

    async def run():
        p = Phone()
        stream = Stream(p, p, p, p)
        stream.last_voice = monotonic() - 4
        stream.busy = True
        queue = asyncio.Queue()
        async with asyncio.TaskGroup() as stream.tasks:
            stream.ack = stream.tasks.create_task(stream.acknowledge(0))
            await header.wait()
            queue.put_nowait(("Claim.", "en"))
            stream.output = stream.tasks.create_task(stream.play_claims(queue, 0))
            await sent.wait()
            # The writer is still busy when a second timer would fire.
            await stream.acknowledge(0)
            queue.put_nowait(({"text": "Claim.", "kind": "answer"}, "en"))

    asyncio.run(asyncio.wait_for(run(), 2))
    assert audio == [b"claim"]
