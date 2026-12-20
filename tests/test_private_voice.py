"""SIMULATED local TTS boundary. No providers or downloads."""

import asyncio
import audioop
import io
from types import SimpleNamespace

import pytest

from app import live
from dialogue import accessibility
from voice import install_piper, private, routing


def forbidden(*args, **kw):
    pytest.fail("unexpected network, prefetch, cache or replay")


@pytest.mark.parametrize("mode", ["gnani", "openai", "local"])
@pytest.mark.parametrize(
    "kind", ["read", "confirm", "applied", "clarify", "answer", "cancelled"]
)
def test_protected_view_bypasses_every_public_path(mode, kind, monkeypatch):
    monkeypatch.setenv("SPEECH", mode)
    monkeypatch.setattr(live, "Whisper", object)
    engine = live.providers()[1]
    monkeypatch.setattr(live, "sentences", forbidden)
    monkeypatch.setattr(engine, "speak", forbidden)
    monkeypatch.setattr(engine, "verified_audio", forbidden, raising=False)
    monkeypatch.setattr(routing.GnaniSynthesiser, "speak", forbidden)
    monkeypatch.setattr(routing.DemoMiniSpeech, "speak", forbidden)
    monkeypatch.setattr(private.Stock, "speak", forbidden)
    calls, audio = [], []

    async def render(text, language):
        calls.append((text, language))
        yield b"ab"

    class Sink:
        async def send_json(self, event):
            pass

        async def send_bytes(self, data):
            audio.append(data)

    class Opening:
        speak = forbidden

        async def close(self):
            pass

    async def run():
        stream = live.Stream(Sink(), SimpleNamespace(phase=kind), None, engine)
        view = {
            "language": "en",
            "text": "Card ending 0123. Your balance is ₹5,200.",
            "kind": kind,
            "sources": [{}],
        }
        if kind != "read":
            view["protected_speech"] = True
        async with asyncio.TaskGroup() as stream.tasks:
            for _ in range(2):
                stream.ack = stream.tasks.create_task(asyncio.sleep(30))
                stream.early = Opening()
                await stream.reply(view, 1)
                await stream.output

    monkeypatch.setattr(private, "piper", render)
    asyncio.run(run())
    assert (
        calls
        == [("Card ending 0 1 2 3. Your balance is 5 thousand 200 rupees.", "en")] * 2
    )
    assert audio == [b"ab"] * 2


def test_template_pronunciations():
    assert (
        private.pronunciation(
            "Aapki ₹9,164 ki EMI 9 September 2027 ko due hai. Account 0001 mein ₹9,46,213 hain.",
            "hinglish",
        )
        == "आपकी 9164 रुपये की ई एम आई 9 सितंबर 2027 को ड्यू है. अकाउंट 0 0 0 1 में 946213 रुपये हैं."
    )
    assert private.pronunciation("आपकी 12 किस्तें बाकी हैं।", "hi") == "आपकी 12 किस्तें बाकी हैं।"
    assert (
        private.pronunciation("EMI on 9 September 2027.", "en")
        == "E M I on 9 September 2027."
    )
    assert (
        private.pronunciation("Debit card 0123 par ATM band hai.", "hinglish")
        == "डेबिट कार्ड 0 1 2 3 पर ए टी एम बंद है."
    )


@pytest.mark.parametrize("case", ["missing", "empty", "partial", "regional", "cancel"])
def test_fallback_only_before_any_pcm(case, monkeypatch):
    calls = []

    async def render(text, language):
        assert case != "regional"
        if case == "missing":
            raise FileNotFoundError
        if case == "cancel":
            raise asyncio.CancelledError
        if case == "partial":
            yield b"ab"
            raise RuntimeError

    async def fallback(self, text, language):
        calls.append(language)
        yield b"cd"

    monkeypatch.setattr(private, "piper", render)
    monkeypatch.setattr(private.Stock, "speak", fallback)

    async def run():
        lang = "mr" if case == "regional" else "hi"
        stream = private.private_audio("SIMULATED", lang)
        if case == "partial":
            assert await anext(stream) == b"ab"
            with pytest.raises(RuntimeError):
                await anext(stream)
            assert not calls
        elif case == "cancel":
            with pytest.raises(asyncio.CancelledError):
                await anext(stream)
            assert not calls
        else:
            assert [part async for part in stream] == [b"cd"]
            assert calls == [lang]

    asyncio.run(run())


def test_stdin_only_resampling_and_slow_voice(monkeypatch):
    raw = bytes(range(256)) * 20
    pieces = iter([raw[:1], raw[1:3003], raw[3003:], b""])
    writes = []

    async def read(size):
        return next(pieces)

    async def wait():
        return 0

    async def spawn(*args, **kw):
        assert "SIMULATED" not in str(args) and "SIMULATED" not in str(kw)
        assert kw["stderr"] == asyncio.subprocess.DEVNULL
        assert kw["env"] == {"LANG": "C.UTF-8"}
        assert "hi_IN-priyamvada-medium.onnx" in args[2]
        assert "1.25" in args and "--output_raw" in args
        return SimpleNamespace(
            stdin=SimpleNamespace(write=writes.append, close=lambda: None),
            stdout=SimpleNamespace(read=read),
            wait=wait,
            returncode=0,
        )

    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)

    async def run():
        accessibility.slow_voice.set(True)
        return b"".join([x async for x in private.piper("SIMULATED", "hinglish")])

    expected = audioop.ratecv(raw, 2, 1, 22050, 16000, None)[0]
    assert asyncio.run(run()) == audioop.mul(expected, 2, 0.57)
    assert writes == [b"SIMULATED\n"]


def test_reject_unverified_asset_before_install(monkeypatch, tmp_path):
    monkeypatch.setattr(
        install_piper, "urlopen", lambda *a, **kw: io.BytesIO(b"broken")
    )
    target = tmp_path / "piper"
    with pytest.raises(ValueError, match="SHA256"):
        install_piper.install(target)
    assert not target.exists()


def test_month_tenure_and_due_amount():
    assert (
        private.pronunciation("18 mahine ki FD. Account 0123.", "hinglish")
        == "18 महीने की एफ डी. अकाउंट 0 1 2 3."
    )
    assert (
        private.pronunciation(
            "Aapki EMI har mahine ₹9,164 hai. Due date 9 September 2027.", "hinglish"
        )
        == "आपकी ई एम आई हर महीने 9164 रुपये है. ड्यू डेट 9 सितंबर 2027."
    )


class Child:
    def __init__(self):
        self.inputs = []
        self.returncode = None
        self.stdin = SimpleNamespace(write=self.inputs.append, close=lambda: None)
        self.stdout = asyncio.StreamReader()
        self.stdout.feed_data(b"abcd")
        self.stdout.feed_eof()

    def kill(self):
        self.returncode = -1

    async def wait(self):
        if self.returncode is None:
            self.returncode = 0
        return self.returncode


@pytest.mark.parametrize("change", ["language", "speed", "expired", "dead", "cancel"])
def test_unused_standby_has_empty_stdin_and_is_reaped(change, monkeypatch):
    async def run():
        child = Child()

        async def spawn(language):
            assert language == "hi"
            return child

        monkeypatch.setattr(private, "spawn", spawn)
        async with asyncio.TaskGroup() as tasks:
            idle = private.Standby(tasks)
            await idle.prepare("gu")
            assert idle.proc is None
            await idle.prepare("hi", ttl=0 if change == "expired" else 15)
            if change == "expired":
                await idle.timer
            if change == "speed":
                accessibility.slow_voice.set(True)
            if change == "dead":
                child.returncode = 1
            if change == "cancel":
                await idle.close()
            assert await idle.take("hinglish" if change == "language" else "hi") is None
            assert child.returncode is not None and not child.inputs
            assert child.stdout.at_eof()

    asyncio.run(run())


def test_standby_only_receives_verified_reply(caller, monkeypatch):
    from control.local import LocalCall
    from scripts.benchmark.pauses import LOUD
    from tests.test_recognition_retry import Phone

    async def run():
        call = LocalCall(caller.control, caller.entry.customer_id, "en")
        phone = Phone()
        child = Child()
        starts = []

        async def spawn(language):
            starts.append(language)
            return child

        monkeypatch.setattr(private, "spawn", spawn)
        monkeypatch.setattr(private.Stock, "speak", forbidden)
        stream = live.Stream(phone, call, phone, phone)
        try:
            async with asyncio.TaskGroup() as tasks:
                stream.tasks = tasks
                stream.standby = private.Standby(tasks)
                prompt = call.step(call.cursor, "turn", "What is my next EMI?")
                assert prompt["kind"] == "verify"
                await stream.reply(prompt)
                await stream.output
                assert starts == ["en"] and not child.inputs and stream.paused
                await stream.frame(LOUD)
                assert stream.input is None and not stream.pre
                phone.speak = forbidden
                await stream.event(
                    {
                        "action": "verify",
                        "cursor": call.cursor,
                        "value": caller.entry.code,
                    }
                )
                await stream.output
                view = phone.views[-1]
                assert (
                    call.proof and view["kind"] == "read" and view["protected_speech"]
                )
                assert starts == ["en"]
                assert child.inputs == [
                    (private.pronunciation(view["text"], "en") + "\n").encode()
                ]
                assert child.returncode == 0 and await stream.standby.take("en") is None
        finally:
            call.close()

    asyncio.run(run())


def test_disconnect_during_verification_reaps_idle_child(monkeypatch):
    async def run():
        child = Child()

        async def spawn(language):
            return child

        monkeypatch.setattr(private, "spawn", spawn)
        stream = live.Stream(None, SimpleNamespace(phase="verify"), None, None)

        async def disconnect():
            await stream.standby.prepare("hinglish")
            raise live.WebSocketDisconnect

        monkeypatch.setattr(stream, "receive_events", disconnect)
        with pytest.raises(ExceptionGroup) as result:
            await stream.run()
        assert isinstance(result.value.exceptions[0], live.WebSocketDisconnect)
        assert child.returncode == -1 and not child.inputs

    asyncio.run(run())
