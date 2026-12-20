"""12-recovery. Synthetic PCM and recogniser events, SIMULATED bank and queue."""

import asyncio

import pytest

from app.live import WELCOME, Stream
from control.local import Stale
from scripts.benchmark.pauses import LOUD
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401
from tests.test_recognition_retry import Phone, turn
from voice.providers import Transcript
from voice.recognition import PERSON, RETRY


class Replay(Phone):
    early_commit = True
    cancel_prefix = True

    def __init__(self, call):
        super().__init__()
        self.events = []
        self.call = call
        self.stream = Stream(self, call, self, self)

    async def send_json(self, event):
        self.events.append(event)
        await super().send_json(event)

    async def listen(self, frames):
        async for _ in frames:
            pass
        yield Transcript(self.final.text, self.final.language, False)
        yield self.final

    async def say(self, text, score=None, number=None):
        assert not self.stream.paused
        before = len(self.views)
        await turn(
            self.stream,
            Transcript(text, self.call.session.language, True, number, score),
            count=2,
        )
        assert len(self.views) == before + 1
        return self.views[-1]

    async def keypad(self, action, value=None):
        assert self.stream.paused
        previous = self.stream.input
        await self.stream.frame(LOUD)
        assert self.stream.input is previous and self.stream.frames is None
        await self.stream.event(
            {"action": action, "cursor": self.call.cursor, "value": value}
        )
        await self.stream.output
        return self.views[-1]

    def run(self, lang, scenario):
        async def run():
            async with asyncio.TaskGroup() as self.stream.tasks:
                await self.stream.event({"action": "greet", "value": lang})
                await self.stream.output
                assert b" ".join(self.pcm).decode() == WELCOME[lang]
                await scenario()

        asyncio.run(run())

    def transfers(self):
        return self.call.control.conn.execute(
            "SELECT team FROM transfer WHERE call_id=%s", (self.call.ids["call_id"],)
        ).fetchall()


@pytest.fixture
def replay(live, monkeypatch):  # noqa: F811
    phone = Replay(live)
    phone.requests = fake(monkeypatch, [503] * 16)
    monkeypatch.setattr("voice.private.piper", phone.speak)
    return phone


@pytest.mark.parametrize("choice", ["Hindi", "हिंदी।", "हिन्दी।", "हिन्दी!", "हिंदी, जी।"])
def test_hindi_after_greeting(replay, choice):
    async def scenario():
        v = await replay.say(choice, score=0.3)
        assert v["kind"] == "language" and v["language"] == "hi"
        assert not v["team"] and not replay.requests and not replay.transfers()

    replay.run("en", scenario)


@pytest.mark.parametrize(
    ("lang", "choice", "decline", "balance"),
    [
        (
            "en",
            "English.",
            "No, don’t transfer me to an agent",
            "What is my savings account balance?",
        ),
        ("hi", "हिन्दी।", "नहीं, धन्यवाद।", "मेरे बचत खाते में कितना पैसा है?"),
        (
            "hinglish",
            "Hinglish!",
            "Nahi, mujhe agent nahi chahiye",
            "Mere savings account ka balance batao",
        ),
    ],
)
def test_warning_recovery(replay, simulation, caplog, lang, choice, decline, balance):
    call = replay.call
    synthetic = "9" * 4

    async def scenario():
        assert (await replay.say(choice))["language"] == lang
        for warning in (
            synthetic,
            "PIN " + synthetic + " transfer me to an agent",
            "nau नौ nine 9",
        ):
            v = await replay.say(warning)
            assert v["kind"] == "handoff" and v["team"] == "General"
            assert not call.numbers.pending and not call.proof
            stale = call.cursor
            v = await replay.say(decline)
            assert v["kind"] == "clarify" and not v["team"] and v["language"] == lang
            with pytest.raises(Stale):
                call.step(stale, "accept")
            with pytest.raises(Stale):
                call.step(call.cursor, "accept")
        assert not replay.requests and not call.session.provider.samples
        v = await replay.say(balance)
        assert v["kind"] == "verify" and not v["team"] and not v["protected_speech"]
        assert not call.proof
        v = await replay.keypad("verify", simulation[1][0]["code"])
        assert v["kind"] == "clarify" and v["protected_speech"]
        assert call.proof and call.session.labels
        v = await replay.say("zero zero zero one")
        assert v["kind"] == "read" and "0001" in v["text"] and v["protected_speech"]
        assert not replay.transfers()

    replay.run("en", scenario)
    audit = call.control.conn.execute(
        "SELECT event,detail,reason FROM audit_event WHERE call_id=%s",
        (call.ids["call_id"],),
    ).fetchall()
    sinks = str(
        (
            audit,
            replay.requests,
            call.session.public_history,
            call.session.provider.samples,
            [e.get("text", e.get("view", {}).get("text")) for e in replay.events],
            b" ".join(replay.pcm).decode(),
            caplog.text,
        )
    )
    for marker in (synthetic, "nau नौ nine", "transfer me to an agent"):
        assert marker not in sinks


@pytest.mark.parametrize(
    ("lang", "ask", "no", "yes"),
    [
        ("en", "I want a human agent", "no", "yes"),
        ("hi", "मुझे प्रतिनिधि से बात करनी है", "नहीं", "हाँ"),
        ("hinglish", "mujhe insaan se baat karni hai", "nahi", "haan"),
    ],
)
def test_exhaustion_and_consent(replay, lang, ask, no, yes):
    async def scenario():
        cursor = replay.call.cursor
        for text, expected in [("", RETRY), ("[noise]", PERSON), ("...", PERSON)]:
            assert (await replay.say(text))["text"] == expected[lang]
            assert replay.call.cursor == cursor and not replay.transfers()
        assert (await replay.say(ask))["kind"] == "handoff"
        assert (await replay.say(no, score=0.3))["kind"] == "clarify"
        assert not replay.transfers() and not replay.call.handoff.offer
        assert (await replay.say(""))["text"] == RETRY[lang]
        offer = await replay.say(ask)
        assert offer["kind"] == "handoff" and not replay.transfers()
        assert (await replay.say(yes))["kind"] == "acknowledged"
        assert replay.transfers() == [(offer["team"],)]

    replay.run(lang, scenario)
