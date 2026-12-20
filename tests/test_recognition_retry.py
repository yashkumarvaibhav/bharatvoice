"""Synthetic recognition turns through live endpointing and SIMULATED audit."""

import asyncio
from unittest.mock import Mock

import pytest

from app.languages import LEGACY, UNSUPPORTED
from app.live import Stream
from control.local import LocalCall
from scripts.benchmark.pauses import LOUD, SILENCE
from voice.providers import Transcript
from voice.recognition import PERSON, RETRY, confidence, retry_reason
from voice.routing import RoutedRecogniser


class Phone:
    def __init__(self):
        self.views = []
        self.pcm = []

    async def send_json(self, event):
        if event["type"] == "reply":
            self.views.append(event["view"])

    async def send_bytes(self, pcm):
        self.pcm.append(pcm)

    async def listen(self, frames):
        async for _ in frames:
            pass
        yield self.final

    async def speak(self, text, lang):
        yield text.encode()


async def turn(stream, final, count=10):
    stream.asr.final = final
    for frame in [LOUD] * count + [SILENCE] * 15:
        await stream.frame(frame)
    await stream.input
    await stream.output


@pytest.mark.parametrize("lang", LEGACY)
@pytest.mark.parametrize(
    ("text", "score", "reason"),
    [
        ("  ", None, "empty"),
        ("FD 18\ufffd", 0.99, "noise"),
        ("[noise] ... um, uh!", None, "noise"),
        ("हम्म... उम्म", None, "noise"),
        ("temporarily block my debit card", 0.35, "low_confidence"),
        ("x!", None, "too_short"),
        ("你好世界", None, "language"),
    ],
)
def test_retry_before_any_dispatch(caller, db, lang, text, score, reason):
    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    call.speech = Mock(side_effect=AssertionError("Unexpected dialogue dispatch"))
    call.step = Mock(side_effect=AssertionError("Unexpected control dispatch"))
    cursor = call.cursor
    phone = Phone()

    async def run():
        stream = Stream(phone, call, phone, phone)
        async with asyncio.TaskGroup() as stream.tasks:
            await turn(stream, Transcript(text, lang, True, confidence=score))
            assert not stream.busy and not stream.paused and stream.ack is None

    try:
        asyncio.run(run())
        assert call.cursor == cursor and call.phase == "ready"
        expected = UNSUPPORTED if reason == "language" else RETRY[lang]
        assert [v["text"] for v in phone.views] == [expected]
        assert b" ".join(phone.pcm).decode() == expected
        assert db.execute(
            "SELECT event,detail FROM audit_event WHERE call_id=%s",
            (call.ids["call_id"],),
        ).fetchall() == [("recognition_retry", reason)]
        call.step.assert_not_called()
        call.speech.assert_not_called()
    finally:
        call.close()


@pytest.mark.parametrize("lang", LEGACY)
def test_short_replies_reset_streak_and_person_is_only_offered(caller, db, lang):
    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    speech = call.speech
    call.speech = Mock(return_value={"text": "OK", "language": lang})
    phone = Phone()
    replies = ["haan", "yes", "no", "ji", "हाँ", "जी", "नहीं", "FD"]

    async def run():
        stream = Stream(phone, call, phone, phone)
        async with asyncio.TaskGroup() as stream.tasks:
            await turn(stream, Transcript("", "unknown", True))
            await turn(stream, Transcript("hmm", "en", True))
            assert [v["text"] for v in phone.views] == [RETRY[lang], PERSON[lang]]
            call.speech.assert_not_called()
            for text in replies:
                await turn(stream, Transcript(text, lang, True, confidence=0.2))
                assert phone.views[-1]["text"] == "OK"
                assert call.speech.call_args.args[1] == text.casefold()
            await turn(stream, Transcript("...", lang, True))
            assert phone.views[-1]["text"] == RETRY[lang]
            assert call.speech.call_count == len(replies)
            call.speech = speech
            await turn(stream, Transcript("[noise]", lang, True))
            assert phone.views[-1]["text"] == PERSON[lang]
            word = "प्रतिनिधि" if lang == "hi" else "agent"
            await turn(stream, Transcript(word, lang, True))
            assert phone.views[-1]["queue"] == "General"

    try:
        asyncio.run(run())
        assert not db.execute(
            "SELECT 1 FROM transfer WHERE call_id=%s", (call.ids["call_id"],)
        ).fetchone()
    finally:
        call.close()


@pytest.mark.parametrize("lang", LEGACY)
def test_keypad_stays_in_control(caller, lang, monkeypatch):
    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    phone = Phone()
    # Exercise the private path without requiring installed voices in unit CI.
    monkeypatch.setattr("voice.private.piper", phone.speak)
    phone.speak = Mock(
        side_effect=AssertionError("Protected choice reached public TTS")
    )

    async def run():
        call.step(call.cursor, "turn", "What is my balance?")
        stream = Stream(phone, call, phone, phone)
        async with asyncio.TaskGroup() as stream.tasks:
            assert stream.paused
            await stream.frame(LOUD)
            assert stream.input is None
            await stream.event(
                {"action": "verify", "cursor": call.cursor, "value": caller.entry.code}
            )
            assert call.proof and not stream.recognition_failures
        assert phone.pcm

    try:
        asyncio.run(run())
    finally:
        call.close()


def test_reliability_boundaries():
    for text in (
        "um, how much is my balance?",
        "dobara batao",
        "say that again",
        "मुझे English में बताओ",
        "मेरा खाता",
        "हाँ जी",
        "नहीं",
        "bas",
    ):
        assert retry_reason(Transcript(text, "hinglish", True), 12) is None
    assert retry_reason(Transcript("bonjour", "fr-FR", True), 12) == "language"
    assert retry_reason(Transcript("xy", "en", True), 9) is None
    assert retry_reason(Transcript("xy", "en", True), 10) == "too_short"
    assert retry_reason(Transcript("xy", "en", True, confidence=0.6), 10) is None
    assert (
        retry_reason(Transcript("balance", "en", True, number_confidence=0.1), 12)
        is None
    )
    assert confidence({"logprobs": [{"logprob": -2.0}]}) < 0.6
    assert confidence({"confidence": 0}) == 0
    assert confidence({"confidence": -1}) is None


def test_gnani_empty_final_is_a_retry_not_another_decode(monkeypatch):
    asr = RoutedRecogniser({"en": "gnani"})

    async def frames():
        yield LOUD

    async def empty(source):
        async for _ in source:
            pass
        yield Transcript("", "unknown", True)

    monkeypatch.setattr(asr.gnani, "listen", empty)
    monkeypatch.setattr(asr.openai, "listen", Mock(side_effect=AssertionError))

    async def run():
        return [t async for t in asr.listen(frames())]

    assert asyncio.run(run()) == [Transcript("", "unknown", True)]


def test_partial_only_and_resumed_capture(caller, db):
    """A dropped partial cannot dispatch. Count speech across a tentative endpoint."""
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.speech = Mock(side_effect=AssertionError("Unexpected dialogue dispatch"))
    phone = Phone()

    async def run():
        stream = Stream(phone, call, phone, phone)
        async with asyncio.TaskGroup() as stream.tasks:
            await turn(stream, Transcript("block card", "en", False))
            phone.final = Transcript("xy", "en", True)
            for frame in [LOUD] * 5 + [SILENCE] * 6:
                await stream.frame(frame)
            assert stream.guard
            await asyncio.sleep(0)
            await turn(stream, phone.final, count=5)
            assert stream.speech_frames == 10

    try:
        asyncio.run(run())
        assert [v["text"] for v in phone.views] == [RETRY["en"], PERSON["en"]]
        assert db.execute(
            "SELECT detail FROM audit_event WHERE call_id=%s ORDER BY event_id",
            (call.ids["call_id"],),
        ).fetchall() == [("empty",), ("too_short",)]
    finally:
        call.close()


def test_live_receipt():
    import json
    from pathlib import Path

    receipt = json.loads(Path("bench/results-02d/fix2/recognition.json").read_text())
    assert receipt["events"] == [["recognition_retry", "empty"]]
    assert receipt["reply"] == RETRY["en"] and receipt["pcm_chunks"] > 0
    assert receipt["waiting_for_caller"]
    assert receipt["writer_samples"] == receipt["writes"] == 0
    for provider, key in (
        ("gnani", "gnani_speech_credits"),
        ("openai", "openai_speech_usd"),
    ):
        assert sum(
            r["cost"] for r in receipt["speech"] if r["provider"] == provider
        ) == round(receipt["spend"][key] * 1e9)
