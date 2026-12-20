"""SIMULATED delayed writer and backpressured audio. No providers."""

import asyncio
from threading import Event, get_ident
from time import monotonic
from types import SimpleNamespace

import httpx
import pytest

from app.live import Stream
from dialogue import cache_writer, hedge
from dialogue.llm import Model
from voice import private
from voice.playback import sentences
from voice.providers import Transcript


@pytest.mark.parametrize("hedged", [False, True])
def test_writer_reader_owns_delayed_tail(hedged):
    reading, tail, closed = Event(), Event(), Event()
    actions = []

    class Delayed(httpx.SyncByteStream):
        def __iter__(self):
            yield (
                b'data: {"choices":[{"delta":{"content":"ok"},"finish_reason":"stop"}],'
                b'"usage":{"prompt_tokens":1}}\n\n'
            )
            actions.append(("read", get_ident()))
            reading.set()
            assert tail.wait(5)
            actions.append(("returned", get_ident()))
            yield b"data: [DONE]\n\n"

        def close(self):
            actions.append(("response", get_ident()))

    class Client(httpx.Client):
        def close(self):
            actions.append(("client", get_ident()))
            super().close()
            closed.set()

    def evaluate(model, _):
        model.client = Client(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, stream=Delayed())
            )
        )
        text, _ = cache_writer.receive(
            model, "openai", "https://simulated.invalid", {}, deadline, None
        )
        assert text == "ok" and reading.wait(2)
        model.samples.append(
            {
                "stage": "grounding",
                "status": "checked",
                "rejections": [],
                "blocked": False,
                "answered_by": "fixture",
            }
        )
        return [SimpleNamespace(reply=SimpleNamespace(kind="answer"))]

    model = Model("openai")
    deadline = monotonic() + 5
    try:
        if hedged:
            hedge.run(
                model,
                None,
                {"deadline": deadline, "compact": ""},
                {"evidence_ids": []},
                4,
                evaluate,
            )
        else:
            evaluate(model, None)
        model.close()
        assert not closed.is_set()
    finally:
        tail.set()
    assert closed.wait(2)
    assert [action for action, _ in actions] == [
        "read",
        "returned",
        "response",
        "client",
    ]
    assert len({thread for _, thread in actions[:3]}) == 1


def test_exited_child_with_buffered_stdout(monkeypatch):
    async def run():
        stdout = asyncio.StreamReader()
        stdout.feed_data(bytes(140_000))
        stdout.feed_eof()

        async def spawn(*args, **kwargs):
            return SimpleNamespace(
                stdin=SimpleNamespace(write=lambda _: None, close=lambda: None),
                stdout=stdout,
                returncode=0,
                wait=lambda: asyncio.sleep(0),
            )

        monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
        audio = private.piper("SIMULATED", "en")
        assert await anext(audio)
        await audio.aclose()
        assert stdout.at_eof()

    asyncio.run(run())


@pytest.mark.parametrize("text", ["One.", "One. Two."])
def test_closing_playback_awaits_provider_cleanup(text):
    closed = set()

    class Voice:
        async def speak(self, part, language):
            try:
                while True:
                    yield b"pcm"
            finally:
                closed.add(part)

    async def run():
        stream = sentences(Voice(), text, "en")
        await anext(stream)
        await asyncio.sleep(0)  # let the prefetch queue fill
        await stream.aclose()
        assert closed == set(text.split())

    asyncio.run(run())


def test_cancel_during_partial_caption_closes_asr():
    class Phone:
        phase = "ready"

        async def listen(self, chunks):
            try:
                yield Transcript("SIMULATED", "en", False)
            finally:
                self.closed = True

        async def send_json(self, msg):
            self.sending.set()
            await asyncio.Future()

    async def run():
        phone = Phone()
        phone.sending = asyncio.Event()
        stream = Stream(phone, phone, phone, None)
        task = asyncio.create_task(
            stream.recognise(asyncio.Queue(), stream.generation, {})
        )
        await asyncio.wait_for(phone.sending.wait(), 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert phone.closed

    asyncio.run(run())
