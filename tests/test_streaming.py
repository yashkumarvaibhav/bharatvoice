"""AWS protocol regression through the loopback WebSocket handler, without any SDK or credentials."""

import asyncio
import sys
from types import ModuleType
from types import SimpleNamespace as Obj

import pytest

from app import live
from voice import cloud


class Event:
    def __init__(self, *results, empty=False):
        self.value = Obj(transcript=None if empty else Obj(results=list(results)))


def result(text, partial):
    return Obj(
        alternatives=[Obj(transcript=text)], language_code="en-IN", is_partial=partial
    )


class Duplex:
    def __init__(self, fail):
        self.fail = fail
        self.input_stream = self
        self.sent = asyncio.Event()
        self.closed = asyncio.Event()
        self.count = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.exited = True

    async def send(self, chunk):
        assert len(chunk.audio_chunk) == 3200
        self.count += 1
        self.sent.set()

    async def close(self):
        self.closed.set()

    async def start_stream_transcription(self, **options):
        assert options["identify_multiple_languages"]
        assert options["language_options"] == "en-IN,hi-IN"
        await asyncio.sleep(0.01)
        return self

    async def await_output(self):
        return None, self.events()

    async def events(self):
        await self.sent.wait()
        yield Event(empty=True)
        yield Event()
        yield Event(result("account balance", True))
        if self.fail:
            yield Obj(value="unsafe provider diagnostic")
            return
        yield Event(result("my account", False))
        await self.closed.wait()
        yield Event(result("balance", False))


class Socket:
    def __init__(self):
        self.headers = {"host": "localhost", "origin": "http://localhost"}
        self.queue = asyncio.Queue()
        self.messages = []
        self.code = None

    async def accept(self):
        pass

    async def receive_text(self):
        return "0" * 10

    async def receive(self):
        return await self.queue.get()

    async def send_bytes(self, chunk):
        self.messages.append(chunk)

    async def send_json(self, msg):
        self.messages.append(msg)
        if msg["type"] == "done":
            self.queue.put_nowait({"type": "websocket.disconnect"})

    async def close(self, code, reason=""):
        self.code = code


class Call:
    phase = "ready"
    cursor = "test"
    session = Obj(language="hi")
    control = Obj(conn=Obj(close=lambda: None))

    def step(self, cursor, action, text):
        assert action == "turn" and text == "my account balance"
        return {"text": "SIMULATED", "language": self.session.language}

    def close(self):
        pass

    async def speak(self, text, language):
        await asyncio.sleep(0.07)
        assert language == "hi" and self.session.detected == "en"
        yield bytes(100)


@pytest.mark.parametrize("fail", [False, True])
def test_transcribe_socket(monkeypatch, fail, caplog, tmp_path):
    module = ModuleType("aws_sdk_transcribe_streaming.models")
    module.AudioEvent = Obj
    module.AudioStreamAudioEvent = lambda x: x
    module.TranscriptResultStreamTranscriptEvent = Event
    monkeypatch.setitem(sys.modules, module.__name__, module)
    monkeypatch.setattr(cloud, "LIVE_RESERVED", 15)
    reserve = cloud.reserve
    calls = []

    def budget(**kw):
        calls.append(kw)
        return reserve(path=tmp_path / "ledger", **kw)

    monkeypatch.setattr(cloud, "reserve", budget)
    socket = Socket()
    stream = Duplex(fail)
    engine = cloud.Transcribe(None)

    async def client():
        return stream

    monkeypatch.setattr(engine, "client", client)
    monkeypatch.setattr(live, "open_call", lambda *_: Call())
    monkeypatch.setattr(live.app.state, "key", None, raising=False)
    monkeypatch.setattr(live.app.state, "engines", (engine, Call()), raising=False)

    async def run():
        task = asyncio.create_task(live.call_socket(socket))
        # TC1.02-en speech/silence mask, measured in 100 ms windows at RMS >400.
        mask = "01110111111111111100000001101111111111111111111111100"
        for loud in mask + "0" * 10:
            if task.done():
                break
            pcm = b"\xff\x1f" * 1600 if loud == "1" else bytes(3200)
            socket.queue.put_nowait({"type": "websocket.receive", "bytes": pcm})
            await asyncio.sleep(0.004)
        await asyncio.wait_for(task, 2)

    asyncio.run(run())
    assert "unsafe provider diagnostic" not in caplog.text
    assert len(calls) == 1
    assert socket.code == (1013 if fail else None)
    assert stream.exited
    if not fail:
        assert stream.closed.is_set() and stream.count == 60
        assert [m["type"] for m in socket.messages if isinstance(m, dict)] == [
            "admitted",
            "stop",
            "partial",
            "stop",
            "reply",
            "done",
        ]


@pytest.mark.parametrize(
    "partial",
    [
        "Do not block my card",
        "कार्ड ब्लॉक मत करो",
        "permanent nahi temporary",
        "ATM chalu rehne do",
        "block",
        "enable POS",
    ],
)
def test_neutral(partial):
    assert live.caption(partial) == ""


def test_finalising_barge():
    from voice.providers import Transcript

    class Correction(Call):
        def __init__(self):
            self.seen = []
            self.turns = 0

        def step(self, cursor, action, text):
            self.seen.append(text)
            self.phase = "verify"
            return {"text": "SIMULATED", "language": "hi"}

        async def listen(self, frames):
            self.turns += 1
            number = self.turns
            async for _ in frames:
                pass
            if number == 1:
                await asyncio.sleep(0.03)
            yield Transcript("block" if number == 1 else "wait", "en", True)

    async def run():
        call = Correction()
        ws = Socket()
        stream = live.Stream(ws, call, call, call)
        async with asyncio.TaskGroup() as stream.tasks:
            for _ in range(2):
                await stream.frame(b"\xff\x1f" * 1600)
                for _ in range(9):
                    await stream.frame(bytes(3200))
                await asyncio.sleep(0.005)
            await stream.frame(b"\xff\x1f" * 1600)
        assert call.turns == 2
        assert call.seen == ["wait"]
        assert (
            len(
                [m for m in ws.messages if isinstance(m, dict) and m["type"] == "reply"]
            )
            == 1
        )

    asyncio.run(run())


def test_overlap_during_control():
    from threading import Event as ThreadEvent

    from voice.providers import Transcript

    started, release = ThreadEvent(), ThreadEvent()

    class Worker(Call):
        def __init__(self):
            self.actions = []
            self.samples = iter(["temporary block debit card", "wait"])

        def step(self, cursor, action, text=None):
            self.actions.append((action, text))
            if text == "temporary block debit card":
                started.set()
                assert release.wait(2)
                self.phase = "confirm"
            else:
                self.phase = "ready"
            return {"text": "SIMULATED", "language": "hi"}

        async def listen(self, chunks):
            async for _ in chunks:
                pass
            yield Transcript(next(self.samples), "en", True)

    async def run():
        ws = Socket()
        call = Worker()
        stream = live.Stream(ws, call, call, call)

        async def speak():
            await stream.frame(b"\xff\x1f" * 1600)
            for _ in range(9):
                await stream.frame(bytes(3200))

        async with asyncio.TaskGroup() as stream.tasks:
            await speak()
            assert await asyncio.to_thread(started.wait, 2)
            await speak()
            release.set()
        assert call.actions == [
            ("turn", "temporary block debit card"),
            ("cancel", None),
            ("turn", "wait"),
        ]
        assert (
            sum(m["type"] == "reply" for m in ws.messages if isinstance(m, dict)) == 1
        )

    asyncio.run(run())
