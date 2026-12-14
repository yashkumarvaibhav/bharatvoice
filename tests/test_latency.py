"""Offline regressions for the SIMULATED fast path."""

import asyncio
from threading import Event
from types import SimpleNamespace

from app.contracts import result
from app.live import Stream
from dialogue import llm
from dialogue.session import Session
from voice.playback import sentences
from voice.providers import Transcript


def test_fast_or_deadline(monkeypatch):
    calls = []
    released = Event()
    model = llm.Model("openai", "live")

    def slow(*args):
        calls.append("model")
        released.wait(2)
        return llm.Understanding(intent="balance")

    monkeypatch.setattr(model, "request", slow)
    monkeypatch.setattr(llm, "LIVE_SECONDS", 0.05)
    s = Session(
        lambda req: calls.append(req.intent) or result("DENIED_UNVERIFIED"),
        provider=model,
    )
    s.cascade = True
    try:
        assert s.turn("temporarily block my debit card").kind == "verify"
        assert calls == ["debit_action"]
        s.clear()
        assert s.turn("both balances separately").kind == "clarify"
    finally:
        released.set()
        model.close()
    assert calls == ["debit_action", "model"] and not s.active


def test_ordered_overlap_and_cancel():
    async def run():
        started = asyncio.Event()
        stopped = asyncio.Event()

        class Voice:
            async def speak(self, text, lang):
                if text == "Rate 1.25.":
                    yield b"a"
                    await asyncio.wait_for(started.wait(), 1)
                    yield b"b"
                else:
                    assert text == "Next. Last."
                    started.set()
                    try:
                        for _ in range(12):
                            yield b"c"
                    finally:
                        stopped.set()

        stream = sentences(Voice(), "Rate 1.25. Next. Last.", "en")
        assert b"".join([x async for x in stream]) == b"ab" + b"c" * 12
        started.clear()
        stopped.clear()
        stream = sentences(Voice(), "Rate 1.25. Next. Last.", "en")
        assert await anext(stream) == b"a"
        await started.wait()
        await stream.aclose()
        await asyncio.wait_for(stopped.wait(), 1)

    asyncio.run(run())


def test_pause_replays_entire_prefix_without_submitting_clipped_turn():
    heard = []
    actions = []
    outputs = []

    class Phone:
        phase = "ready"
        cursor = "test"
        session = SimpleNamespace(language="en")

        async def listen(self, chunks):
            heard.append([c async for c in chunks])
            yield Transcript("balance", "en", True)

        async def speak(self, *args):
            yield bytes(3200)

        async def send_bytes(self, b):
            pass

        async def send_json(self, m):
            outputs.append(m["type"])

        def step(self, *args):
            actions.append(args[1])
            self.phase = "verify"
            return {"text": "Verify", "language": "en"}

    async def run():
        phone = Phone()
        stream = Stream(phone, phone, phone, phone)
        loud = b"\xff\x1f" * 1600
        quiet = bytes(3200)
        prefix = [loud] * 12 + [quiet] * 7
        async with asyncio.TaskGroup() as stream.tasks:
            for frame in prefix:
                await stream.frame(frame)
            await asyncio.sleep(0.01)
            assert len(heard[0]) == 15 and not actions
            for frame in [loud] + [quiet] * 9:
                await stream.frame(frame)
            await stream.input
            assert stream.paused
            await stream.frame(loud)
            assert not stream.frames
        assert heard[1] == prefix + [loud] + [quiet] * 9
        assert actions == ["turn"] and "ack" not in outputs

    asyncio.run(run())


def test_scoped_retraction_vs_ambiguous_pair():
    from dialogue.session import corrected_ending

    s = Session(lambda req: result("DENIED_UNVERIFIED"))
    ambiguous = "temporarily block debit card ending 1234 or ending 4321"
    assert not s.fast_request(ambiguous)
    assert not corrected_ending(ambiguous)
    fixed = "temporarily block debit card ending 1234, sorry, ending 4321"
    assert s.fast_request(fixed).entities.last4 == "4321"
    assert not s.fast_request(fixed + " and ending 9999")


def test_cloud_default_is_cascade(simulation, monkeypatch):
    from app.live import open_call

    monkeypatch.setenv("DATABASE_URL", simulation[0])
    monkeypatch.setenv("SPEECH", "openai")
    monkeypatch.delenv("DIALOGUE", raising=False)
    call = open_call(bytes(32))
    try:
        assert call.session.cascade and call.session.provider.name == "openai"
        assert call.session.provider.client is None
        call.session.provider.close()
    finally:
        call.close()
        call.control.conn.close()
