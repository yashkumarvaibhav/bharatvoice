"""Offline SIMULATED speech contract, including a cancelled partial stream."""

import asyncio
import base64
import json

import pytest

from app.languages import REGIONAL
from dialogue.budget import Limit
from voice import gnani, routing, speech_usage
from voice.providers import Transcript


class Wire:
    def __init__(self, *events):
        self.events = asyncio.Queue()
        self.sent = []
        self.closed = False
        for event in events:
            self.events.put_nowait(event)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        self.closed = True

    async def recv(self):
        return json.dumps(await self.events.get())

    async def send(self, item):
        self.sent.append(item)
        if isinstance(item, str) and json.loads(item).get("type") == "commit":
            self.events.put_nowait(
                {"type": "transcript", "segment_index": 2, "text": "खाता"}
            )

    async def ping(self):
        return asyncio.sleep(0)


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    for name in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(speech_usage, "PATH", tmp_path / "usage.db")
    monkeypatch.setenv("GNANI_API_KEY", "test-only")
    return speech_usage.usage


async def frames():
    yield bytes(1024)
    await asyncio.sleep(0)
    yield b"ab"


async def collect(stream):
    return [x async for x in stream]


def test_prisma(monkeypatch, ledger):
    wire = Wire(
        {"type": "connected"},
        {"type": "speech_start"},
        {
            "type": "transcript",
            "segment_index": 1,
            "text": "Royale",
            "confidence": 0.35,
        },
        {"type": "speech_start"},
    )

    def connect(url, additional_headers, **kw):
        assert url.endswith("/stt/v3/stream")
        assert additional_headers["x-model"] == "prisma-v3.0"
        assert additional_headers["x-format"] == "codemix"
        assert {
            "Royale",
            "Altura",
            "NOMO",
            "SPONT",
            "FCNR",
            "NRE",
            "NRO",
            "NEFT",
            "RTGS",
            "IMPS",
            "Ivy",
            "Eternity",
        } <= set(json.loads(additional_headers["x-keyterms"]))
        return wire

    monkeypatch.setattr(gnani, "connect", connect)
    results = asyncio.run(collect(gnani.GnaniRecogniser().listen(frames())))
    assert [x for x in results if x.final] == [
        Transcript("Royale खाता", "hinglish", True, confidence=0.35)
    ]
    assert wire.sent[:2] == [bytes(1024), b"ab" + bytes(1022)]
    assert wire.closed and ledger()["calls"][0]["units"] == 2048


@pytest.mark.parametrize(
    ("lang", "code"), [("hi", "hi-IN"), ("en", "en-IN"), ("hinglish", "hi-en")]
)
def test_timbre(lang, code, monkeypatch, ledger):
    wire = Wire(
        {"type": "start"},
        *[
            {"type": "audio", "data": {"audio": base64.b64encode(part).decode()}}
            for part in (b"a", b"bcd")
        ],
        {"type": "complete"},
    )
    monkeypatch.setattr(gnani, "connect", lambda *a, **k: wire)
    result = asyncio.run(collect(gnani.GnaniSynthesiser().speak("Hello", lang)))
    assert result == [b"abcd"] and wire.closed
    msg = json.loads(wire.sent[0])
    assert "speed" not in msg
    assert msg["language"] == code and msg["audio_config"]["container"] == "raw"
    assert ledger()["nano_totals"] == {"gnani": 9000000}


@pytest.mark.parametrize("stall", [True, False])
def test_asr_replay(stall, monkeypatch):
    engine = routing.RoutedRecogniser({"en": "gnani"})
    engine.timeout = 0.01

    async def failing(source):
        assert await anext(source) == bytes(1024)
        yield Transcript("partial", "en", False)
        if stall:
            await asyncio.sleep(20)
        raise RuntimeError

    async def fallback(source):
        assert await collect(source) == [bytes(1024), b"ab"]
        yield Transcript("complete", "en", True)

    monkeypatch.setattr(engine.gnani, "listen", failing)
    monkeypatch.setattr(engine.openai, "listen", fallback)
    assert [
        x.text for x in asyncio.run(collect(engine.listen(frames()))) if x.final
    ] == ["complete"]


@pytest.mark.parametrize(
    "mode", ["error", "timeout", "partial", "cancel", "empty", "limit"]
)
def test_no_double_speech(mode, monkeypatch):
    engine = routing.RoutedSynthesiser({"hi": "gnani"})
    engine.timeout = 0.01
    played = []

    async def primary(*args):
        if mode == "partial":
            yield b"first"
        if mode == "timeout":
            await asyncio.sleep(20)
        if mode == "cancel":
            raise asyncio.CancelledError
        if mode == "empty":
            return
        if mode == "limit":
            raise Limit
        raise ValueError

    async def fallback(*args):
        yield b"fallback"

    monkeypatch.setattr(engine.gnani, "speak", primary)
    monkeypatch.setattr(engine.openai, "speak", fallback)

    async def run():
        async for part in engine.speak("hello", "hi"):
            played.append(part)

    if mode in ("partial", "cancel", "limit"):
        with pytest.raises(
            {"partial": ValueError, "cancel": asyncio.CancelledError, "limit": Limit}[
                mode
            ]
        ):
            asyncio.run(run())
        assert played == ([b"first"] if mode == "partial" else [])
    else:
        asyncio.run(run())
        assert played == [b"fallback"]


def test_caps_and_ci(ledger, monkeypatch):
    monkeypatch.setattr(speech_usage, "CAPS", {"gnani": 1800000, "openai": 300000000})
    speech_usage.reserve("gnani", "tts", 1)
    with pytest.raises(Limit):
        speech_usage.reserve("openai", "tts", 1)
    monkeypatch.setenv("CI", "true")
    with pytest.raises(RuntimeError, match="CI"):
        speech_usage.reserve("gnani", "asr", 1)
    assert len(ledger()["calls"]) == 1


def test_openai_fallback_receipts(monkeypatch, ledger):
    from voice import openai_speech

    async def synth(*args):
        yield b"pcm"

    monkeypatch.setattr(openai_speech, "headers", dict)
    monkeypatch.setattr(openai_speech.DemoMiniSpeech, "_synthesize", synth)
    engine = routing.RoutedSynthesiser({"en": "gnani"})
    wire = Wire({"type": "error"})
    monkeypatch.setattr(gnani, "connect", lambda *a, **k: wire)
    assert asyncio.run(collect(engine.speak("Hello", "en"))) == [b"pcm"]
    assert [(r["provider"], r["status"], r["cost"]) for r in ledger()["calls"]] == [
        ("gnani", "retained", 9_000_000),
        ("openai", "settled", 10_000_000),
    ]


def test_empty_fallback_uses_stock_once(monkeypatch):
    async def empty(*args):
        yield b""

    async def local(self, text, lang):
        yield text.encode()

    engine = routing.RoutedSynthesiser({"hi": "gnani"})
    monkeypatch.setattr(engine.gnani, "speak", empty)
    monkeypatch.setattr(engine.openai, "speak", empty)
    monkeypatch.setattr(routing.Stock, "speak", local)
    assert asyncio.run(collect(engine.speak("checked", "hi"))) == [b"checked"]


@pytest.mark.parametrize(("text", "code"), [("", "en-IN"), ("bonjour", "fr-FR")])
def test_gnani_final_metadata(text, code, ledger, monkeypatch):
    class Final(Wire):
        async def send(self, item):
            if isinstance(item, str):
                self.events.put_nowait(
                    {
                        "type": "transcript",
                        "segment_index": 1,
                        "text": text,
                        "detected_language_code": code,
                    }
                )

    wire = Final({"type": "connected"})
    monkeypatch.setattr(gnani, "connect", lambda *a, **kw: wire)
    result = asyncio.run(collect(gnani.GnaniRecogniser().listen(frames())))[-1]
    assert result.final and result.text == text
    if text:
        assert result.language == code
    assert ledger()["calls"][0]["status"] == "settled"


@pytest.mark.parametrize("lang", REGIONAL)
def test_regional_detected_code(lang, ledger, monkeypatch):
    from app.languages import AGAIN
    from voice.recognition import retry_reason

    class Regional(Wire):
        async def send(self, item):
            if isinstance(item, str):
                self.events.put_nowait(
                    {
                        "type": "transcript",
                        "segment_index": 1,
                        "text": AGAIN[lang],
                        "detected_language_code": lang + "-IN",
                    }
                )

    wire = Regional({"type": "connected"})
    monkeypatch.setattr(gnani, "connect", lambda *a, **kw: wire)
    final = asyncio.run(collect(gnani.GnaniRecogniser().listen(frames())))[-1]
    assert final.language == lang and retry_reason(final, 12) is None
    assert gnani.VOICES[lang] == ("timbre-v3.0", "Shruthi", lang + "-IN")


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish", *REGIONAL])
def test_slow_payload(lang, ledger, monkeypatch):
    monkeypatch.setattr("voice.tempo.library", lambda: None)
    from dialogue.accessibility import slow_voice

    wire = Wire({"type": "audio", "data": {"audio": "YWJjZA=="}}, {"type": "complete"})
    monkeypatch.setattr(gnani, "connect", lambda *a, **k: wire)
    token = slow_voice.set(True)
    try:
        asyncio.run(collect(gnani.GnaniSynthesiser().speak("Hello", lang)))
        assert json.loads(wire.sent[0])["speed"] == (
            0.85 if lang == "hinglish" else 0.8
        )
    finally:
        slow_voice.reset(token)


@pytest.mark.parametrize(
    "reply",
    [
        "18 mahine ki FD, ₹1,00,000 par 6.35%?",
        "Aapki EMI har mahine ₹9,164 hai. Due date 9 September 2027.",
    ],
)
def test_month_hint_only_in_hinglish_synthesis(reply, ledger, monkeypatch):
    from voice import openai_speech, private

    wire = Wire({"type": "audio", "data": {"audio": "YWJjZA=="}}, {"type": "complete"})
    monkeypatch.setattr(gnani, "connect", lambda *a, **k: wire)
    asyncio.run(collect(gnani.GnaniSynthesiser().speak(reply, "hinglish")))
    sent = json.loads(wire.sent[0])
    assert sent["language"] == "hi-en"
    assert sent["text"] == reply.replace("mahine", "महीने")
    assert ledger()["calls"][0]["units"] == len(sent["text"])
    assert "महीने" in private.pronunciation(reply, "hinglish")
    assert private.pronunciation("Mahine Mahines", "hinglish") == "महीने Mahines"
    for other in ("hi", "en", *REGIONAL):
        assert private.local_script("mahine", other) == "mahine"

    async def synthesize(auth, prompt, text, **kw):
        assert text == sent["text"]
        yield b"ab"

    fallback = openai_speech.DemoMiniSpeech()
    monkeypatch.setattr(openai_speech, "headers", dict)
    monkeypatch.setattr(fallback, "_synthesize", synthesize)
    assert asyncio.run(collect(fallback.speak(reply, "hinglish"))) == [b"ab"]


def test_local_tempo_once_and_flush(monkeypatch, ledger):
    from contextlib import contextmanager

    from dialogue.accessibility import slow_voice

    calls = []

    @contextmanager
    def tempo(speed):
        assert speed == 0.85

        def stretch(data=None):
            calls.append(data)
            return b"tail" if data is None else b""

        try:
            yield stretch
        finally:
            calls.append("closed")

    wire = Wire(
        {"type": "audio", "data": {"audio": "YQ=="}},
        {"type": "audio", "data": {"audio": "YmNk"}},
        {"type": "complete"},
    )
    monkeypatch.setattr(gnani, "connect", lambda *a, **k: wire)
    monkeypatch.setattr(gnani, "tempo", tempo)

    async def run():
        slow_voice.set(True)
        return await collect(gnani.GnaniSynthesiser().speak("EMI", "hinglish"))

    assert asyncio.run(run()) == [b"tail"]
    assert "speed" not in json.loads(wire.sent[0])
    assert calls == [b"abcd", None, "closed"]
    assert wire.closed and ledger()["calls"][0]["status"] == "settled"


def test_sonic_streaming_duration_when_installed(monkeypatch, ledger):
    import math
    from array import array

    from dialogue.accessibility import slow_voice
    from voice.tempo import library

    if library() is None:
        pytest.skip("optional system libsonic0 unavailable")
    pcm = array("h", (int(3000 * math.sin(i * 0.2)) for i in range(16000))).tobytes()
    wire = Wire(
        *[
            {
                "type": "audio",
                "data": {"audio": base64.b64encode(pcm[i : i + 999]).decode()},
            }
            for i in range(0, len(pcm), 999)
        ],
        {"type": "complete"},
    )
    monkeypatch.setattr(gnani, "connect", lambda *a, **k: wire)

    async def run():
        slow_voice.set(True)
        return await collect(gnani.GnaniSynthesiser().speak("18 mahine", "hinglish"))

    chunks = asyncio.run(run())
    assert len(chunks) > 1 and all(c and len(c) % 2 == 0 for c in chunks)
    assert len(b"".join(chunks)) / len(pcm) == pytest.approx(1 / 0.85, abs=0.05)
    assert "speed" not in json.loads(wire.sent[0])
