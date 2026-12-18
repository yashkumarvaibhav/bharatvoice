import pytest

from app.languages import LANGUAGES
from control.local import LocalCall, Stale
from dialogue import accessibility as access


@pytest.fixture
def call(caller):
    c = LocalCall(caller.control, caller.entry.customer_id, "en")
    try:
        yield c
    finally:
        c.close()


@pytest.mark.parametrize("lang", LANGUAGES)
def test_speed(call, lang):
    on, off, slow, normal = access.SLOW[lang]
    old = call.cursor
    reply = call.speech(old, on.split("|")[0] + "!")
    assert (reply["language"], reply["text"]) == (lang, slow)
    assert call.slow
    with pytest.raises(Stale):
        call.step(old, "turn", "normal speed")
    assert call.step(call.cursor, "turn", off.split("|")[0])["text"] == normal
    assert not call.slow


def test_mixed_speed(call):
    for cue in ("slow karke bolo", "dheere boliye", "please speak slowly"):
        call.speech(call.cursor, cue)
        assert call.slow
        call.speech(call.cursor, "Theek hai, normal bolo.")
        assert not call.slow
    assert not access.match("please speak slowly and block my card", access.SLOW)


def test_fallback_speed_scoped_to_playback(call, monkeypatch):
    import asyncio
    from types import SimpleNamespace

    from app.live import Stream
    from voice import openai_speech as speech

    engine = speech.DemoMiniSpeech()
    seen = []

    async def capture(*args, **kwargs):
        seen.append(kwargs)
        yield b"pcm"

    monkeypatch.setattr(speech, "headers", dict)
    monkeypatch.setattr(speech.speech_usage, "reserve", lambda *_: None)
    monkeypatch.setattr(speech.speech_usage, "finish_tts", lambda *_: None)
    monkeypatch.setattr(engine, "_synthesize", capture)

    async def play(lang):
        assert [part async for part in engine.speak("Hello", lang)] == [b"pcm"]

    async def run():
        for cue in ("please speak slowly", "normal speed"):
            call.step(call.cursor, "turn", cue)
            for lang in ("en", "hinglish"):
                await Stream.produce(SimpleNamespace(call=call), play, lang)
                assert not access.slow_voice.get()

    asyncio.run(run())
    assert seen == [{"speed": 0.8}, {"speed": 0.85}, {}, {}]


@pytest.mark.parametrize("lang", LANGUAGES)
def test_simple(call, lang):
    on, off, simple, normal = access.SIMPLE[lang]
    assert call.speech(call.cursor, on.split("|")[0])["text"] == simple
    assert call.simple and not call.slow
    call.step(call.cursor, "turn", "please speak slowly")
    assert call.speech(call.cursor, off.split("|")[0])["text"] == normal
    assert not call.simple and call.slow
    assert not access.simple_answers.get()


def test_audit_transitions(call, db):
    def records():
        return db.execute(
            "SELECT detail FROM audit_event WHERE call_id=%s AND event='accessibility' ORDER BY event_id",
            (call.ids["call_id"],),
        ).fetchall()

    assert records() == []
    for cue in ("please speak slowly", "simple words please", "normal speed", "normal"):
        call.speech(call.cursor, cue)
    call.close()
    assert records() == [
        ("slow=1 simple=0",),
        ("slow=1 simple=1",),
        ("slow=0 simple=1",),
        ("slow=0 simple=0",),
    ]


def test_slow_skips_warmed_public_clip(monkeypatch):
    from voice.openai_speech import MiniSpeech

    monkeypatch.setattr("dialogue.answers.approved", lambda: True)
    engine = MiniSpeech()
    engine.public_audio["en", "Hello"] = (b"normal",)
    token = access.slow_voice.set(True)
    try:
        assert engine.verified_audio("Hello", "en") is None
    finally:
        access.slow_voice.reset(token)
    assert engine.verified_audio("Hello", "en") == (b"normal",)
