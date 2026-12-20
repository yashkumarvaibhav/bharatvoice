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
