"""12-recovery. Synthetic PCM and recogniser events, SIMULATED bank and queue."""

import asyncio

import pytest

from app.live import WELCOME, Stream
from control.local import Stale
from scripts.benchmark.pauses import LOUD, SILENCE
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
        # A streamed checked claim emits view=None before the final adapter view.
        if event.get("view") is not None:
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
            [e.get("text", (e.get("view") or {}).get("text")) for e in replay.events],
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
        assert (await replay.say(yes, score=0.2))["text"] == RETRY[lang]
        assert not replay.transfers()
        assert (await replay.say(yes))["kind"] == "acknowledged"
        assert replay.transfers() == [(offer["team"],)]

    replay.run(lang, scenario)


@pytest.mark.parametrize(
    ("lang", "question", "ordinal", "correction"),
    [
        ("en", "What is my savings balance?", "first", "No, the second one."),
        ("hi", "मेरे खाते का बैलेंस बताओ", "पहला।", "नहीं, दूसरा।"),
        (
            "hinglish",
            "Mere savings account ka balance batao",
            "pehla",
            "Nahi, doosra wala",
        ),
    ],
)
@pytest.mark.parametrize("correct", [False, True])
def test_silence_then_short_choice(
    replay, simulation, lang, question, ordinal, correction, correct
):
    async def scenario():
        assert (await replay.say(question))["kind"] == "verify"
        assert (await replay.keypad("verify", simulation[1][0]["code"]))[
            "kind"
        ] == "clarify"
        call = replay.call
        labels = call.session.labels
        proof = call.proof
        cursor = call.cursor
        previous = replay.stream.input
        for _ in range(20):
            await replay.stream.frame(SILENCE)
        assert (
            replay.stream.input is previous and replay.stream.recognition_failures == 0
        )
        assert (await replay.say(""))["text"] == RETRY[lang]
        assert (await replay.say("[noise]"))["text"] == PERSON[lang]
        assert (
            call.cursor == cursor
            and call.session.labels == labels
            and call.proof == proof
        )
        assert not call.handoff.offer
        view = await replay.say(correction if correct else ordinal, score=0.4)
        assert view["kind"] == "read" and labels[int(correct)] in view["text"]
        assert replay.stream.recognition_failures == 0 and not replay.transfers()
        assert call.proof == proof and not call.binding

    replay.run(lang, scenario)


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_natural_switches_and_banking_nouns(replay, simulation, lang):
    async def scenario():
        v = await replay.say("मेरे account में available balance कितना है?")
        assert (v["language"], v["kind"]) == ("hi", "verify")
        assert (await replay.keypad("verify", simulation[1][0]["code"]))[
            "kind"
        ] == "clarify"
        proof = replay.call.proof
        switch = "English!" if lang == "en" else "हिन्दी।"
        assert (await replay.say(switch))["language"] == lang
        v = await replay.say("first")
        assert v["kind"] == "read" and "0001" in v["text"]
        for question, expected in [
            ("मेरे दूसरे account ka balance कितना है?", "hinglish"),
            ("मेरे पहले खाते में कितना पैसा है?", "hi"),
            ("Mere doosre account ka balance batao", "hinglish"),
            ("What is my first account balance?", "en"),
        ]:
            v = await replay.say(question)
            assert (v["language"], v["kind"]) == (expected, "read")
            assert replay.call.proof == proof
        assert not replay.transfers()

    replay.run(lang, scenario)


@pytest.mark.parametrize(
    ("lang", "clear", "unclear", "no"),
    [
        ("en", "Regular fixed deposit rate for two years?", "two or three years", "no"),
        ("hi", "दो साल की रेगुलर एफडी पर ब्याज दर क्या है?", "दो या तीन साल", "नहीं"),
        (
            "hinglish",
            "Do saal ki regular FD ka rate kya hai?",
            "do ya teen saal",
            "nahi",
        ),
    ],
)
def test_term_disambiguation(replay, lang, clear, unclear, no):
    # Use the offline approved templates so the public answer can be checked.
    replay.call.session.cascade = False
    provider = replay.call.session.provider
    replay.call.session.provider = None

    async def scenario():
        for question in ("do", unclear):
            v = await replay.say(question)
            assert v["kind"] == "clarify" and not v["team"]
            assert not replay.call.numbers.pending and not v["sources"]
        v = await replay.say(clear, number=0.35)
        assert v["kind"] == "clarify" and replay.call.numbers.pending
        assert (await replay.say(""))["text"] == RETRY[lang]
        assert replay.call.numbers.pending
        assert (await replay.say(no))["kind"] == "clarify"
        assert not replay.call.numbers.pending
        v = await replay.say(clear)
        assert (
            v["kind"] == "answer" and v["sources"] and not replay.call.numbers.pending
        )
        assert not replay.transfers()

    try:
        replay.run(lang, scenario)
    finally:
        replay.call.session.provider = provider


def test_block_still_needs_keypad(replay, db, simulation):
    call = replay.call

    async def scenario():
        assert (await replay.say("temporarily block my debit card"))["kind"] == "verify"
        with pytest.raises(Stale):
            call.speech(call.cursor, "yes")
        v = await replay.keypad("verify", simulation[1][0]["code"])
        assert v["kind"] == "confirm" and v["protected_speech"]
        cursor = call.cursor
        with pytest.raises(Stale):
            call.speech(cursor, "haan")
        assert not db.execute("SELECT 1 FROM card_write").fetchone()
        v = await replay.keypad("confirm")
        assert v["kind"] == "applied"
        with pytest.raises(Stale):
            call.step(cursor, "confirm")
        assert db.execute("SELECT count(*) FROM card_write").fetchone() == (1,)
        assert not replay.transfers()

    replay.run("en", scenario)


def test_decline_then_resume_verified_selection(replay, simulation):
    async def scenario():
        assert (await replay.say("What is my savings balance?"))["kind"] == "verify"
        await replay.keypad("verify", simulation[1][0]["code"])
        proof = replay.call.proof
        before = len(replay.requests)
        assert (await replay.say("nine nine nine nine"))["kind"] == "handoff"
        assert not (await replay.say("No, thanks"))["team"]
        assert replay.call.proof == proof
        view = await replay.say("zero zero zero two")
        assert view["kind"] == "read" and "0002" in view["text"]
        assert len(replay.requests) == before and not replay.transfers()

    replay.run("en", scenario)


def test_lost_credit_is_an_offer_until_accepted(replay, db):
    async def scenario():
        v = await replay.say("I lost my credit card, block it now")
        assert v["kind"] == "handoff" and v["team"] == "Cards" and "?" in v["text"]
        assert not replay.transfers()
        assert (await replay.say("No"))["kind"] == "clarify"
        assert (
            not replay.transfers()
            and not db.execute("SELECT 1 FROM card_write").fetchone()
        )

    replay.run("en", scenario)


def test_hindi_followups_after_spoken_ending(replay, simulation):
    async def scenario():
        assert (await replay.say("मेरे खाते का बैलेंस बताओ"))["kind"] == "verify"
        await replay.keypad("verify", simulation[1][0]["code"])
        proof = replay.call.proof
        for question, field, ending in [
            ("शून्य शून्य शून्य एक", "balance", "0001"),
            ("दूसरे खाते का बैलेंस बताओ", "balance", "0002"),
            ("उसी खाते से आखिरी कटौती कितनी थी?", "last_debit", "0002"),
            ("मेरी अगली किस्त किस दिन है?", "emi_due", None),
        ]:
            v = await replay.say(question)
            assert (v["language"], v["kind"]) == ("hi", "read")
            assert v["protected_speech"] and replay.call.proof == proof
            active = replay.call.session.active
            assert active.intent == field
            if ending:
                assert active.entities.last4 == ending
        assert not replay.transfers()

    replay.run("hi", scenario)


def test_public_question_after_warning(replay, monkeypatch):
    from tests.test_cache_stream import QUESTION, VALID

    requests = fake(monkeypatch, [VALID])

    async def scenario():
        assert (await replay.say("OTP synthetic-canary"))["kind"] == "handoff"
        assert not (await replay.say("no"))["team"]
        assert not requests
        v = await replay.say(QUESTION)
        assert v["kind"] == "answer" and v["sources"]
        assert len(requests) == 1 and "synthetic-canary" not in str(requests)
        assert not replay.transfers()

    replay.run("en", scenario)
