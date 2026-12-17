"""SIMULATED interruption checks against the real serial adapter and stream."""

import asyncio
from time import monotonic

import pytest

from app.live import Stream
from control.local import LocalCall, Stale


class Sink:
    async def send_json(self, event):
        self.events.append(event["type"])

    async def send_bytes(self, pcm):
        self.events.append("pcm")

    async def speak(self, text, lang):
        yield bytes(32000)


@pytest.mark.parametrize("phase", ["verify", "confirm"])
@pytest.mark.parametrize("replacement", [False, True])
def test_interrupt_keypad(caller, db, phase, replacement):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    try:
        call.step(call.cursor, "turn", "temporarily block debit card")
        if phase == "confirm":
            call.step(call.cursor, "verify", caller.entry.code)
        assert call.phase == phase
        old = call.cursor
        if replacement:
            view = call.step(old, "turn", "Compare savings and FD")
            assert view["kind"] == "answer" and "cancelled" in view["text"]
        else:

            async def run():
                sink = Sink()
                sink.events = []
                stream = Stream(sink, call, sink, sink)
                async with asyncio.TaskGroup() as stream.tasks:
                    await stream.frame(b"\xff\x1f" * 1600)
                    assert stream.frames is None and not sink.events
                    await stream.event({"action": "stop"})
                    assert call.phase == "cancelled"

            asyncio.run(run())
        assert (
            not call.binding and not call.session.pending and not call.session.awaiting
        )
        with pytest.raises(Stale):
            call.step(old, "confirm")
        assert not db.execute("SELECT 1 FROM pending_action").fetchone()
        assert not db.execute("SELECT 1 FROM card_write").fetchone()
    finally:
        call.close()


def test_product_interruption_returns_checked_answer(caller):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    try:
        first = call.step(call.cursor, "turn", "Domestic FD for 12 months")
        assert first["sources"]

        async def run():
            sink = Sink()
            sink.events = []
            stream = Stream(sink, call, sink, sink)
            async with asyncio.TaskGroup() as stream.tasks:
                stream.ack = stream.tasks.create_task(asyncio.sleep(10))
                await stream.reply(first, monotonic())
                await stream.output
                await stream.event({"action": "stop"})
                assert sink.events[-1] == "stop"

        asyncio.run(run())
        follow = call.step(call.cursor, "turn", "What about 15 months?")
        assert "7.10%" in follow["text"] and "earlier answer" in follow["text"]
        again = call.step(call.cursor, "turn", "yes")
        assert again["sources"] == first["sources"] and again["text"] == first["text"]
    finally:
        call.close()


def test_rapid_second_question_supersedes_slow_synthesis(caller):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")

    class Delayed(Sink):
        async def speak(self, text, lang):
            if "Savings" in text:
                await asyncio.sleep(5)
            yield bytes(3200)

    async def run():
        sink = Delayed()
        sink.events = []
        stream = Stream(sink, call, sink, sink)
        async with asyncio.TaskGroup() as stream.tasks:
            first = call.step(call.cursor, "turn", "Compare savings and FD")
            stream.ack = stream.tasks.create_task(asyncio.sleep(10))
            await stream.reply(first, monotonic())
            await asyncio.sleep(0)
            await stream.event({"action": "stop"})
            second = call.step(call.cursor, "turn", "Domestic FD for 15 months?")
            await stream.reply(second, monotonic())
            await stream.output
            assert "7.10%" in second["text"] and sink.events.count("reply") == 1

    try:
        asyncio.run(run())
    finally:
        call.close()


@pytest.mark.parametrize(
    ("language", "words"),
    [("en", "stop"), ("hi", "रुको"), ("hinglish", "bas"), ("en", "new question")],
)
def test_onset_flushes_before_decode_or_provider_shutdown(language, words):
    from types import SimpleNamespace

    from voice.providers import Transcript

    async def run():
        heard = asyncio.Event()
        playing = asyncio.Event()
        release = asyncio.Event()

        class Slow(Sink):
            async def speak(self, text, lang):
                yield b"first"
                playing.set()
                try:
                    await asyncio.Future()
                except asyncio.CancelledError:
                    await release.wait()
                    yield b"stale"

            async def listen(self, frames):
                await anext(frames)
                heard.set()
                await release.wait()
                yield Transcript(words, language, True)

        sink = Slow()
        sink.events = []
        call = SimpleNamespace(
            phase="ready", session=SimpleNamespace(language=language)
        )
        stream = Stream(sink, call, sink, sink)
        async with asyncio.TaskGroup() as stream.tasks:
            await stream.reply({"text": "SIMULATED", "language": language})
            await playing.wait()
            try:
                async with asyncio.timeout(0.1):
                    await stream.frame(b"\xff\x1f" * 1600)
                    assert sink.events[-1] == "stop" and not heard.is_set()
                    await heard.wait()
                await stream.event({"action": "mute"})
            finally:
                release.set()
        assert sink.events == ["stop", "reply", "pcm", "stop"]

    asyncio.run(run())
