"""Step 07. SIMULATED caller, no provider or network."""

import asyncio
from unittest.mock import Mock

import pytest

from control.local import LocalCall
from dialogue.answers import block_question, dispute_offer
from dialogue.session import Session
from voice.openai_speech import MiniSpeech


@pytest.mark.parametrize(
    ("choice", "expected"),
    [
        ("पहला वाला खाता।", "hi"),
        ("The first one.", "hi"),
        ("The first one, please don’t switch to English.", "hi"),
        ("The first one. Can we switch to English?", "en"),
    ],
)
def test_balance_preference_survives_keypad(caller, choice, expected):
    call = LocalCall(caller.control, caller.entry.customer_id, "hi")
    verify = call.step(call.cursor, "turn", "मेरे बचत खाते में कितना पैसा है?")
    assert (verify["kind"], verify["language"]) == ("verify", "hi")
    accounts = call.step(call.cursor, "verify", caller.entry.code)
    assert (accounts["kind"], accounts["language"]) == ("clarify", "hi")
    label = call.session.labels[0]
    call.session.detected = "en"
    read = call.step(call.cursor, "turn", choice)
    assert (read["kind"], read["language"]) == ("read", expected)
    assert label in read["text"] and "₹" in read["text"]
    assert read["text"].startswith("खाते" if expected == "hi" else "Account ending")
    call.close()


def test_dispute_does_not_wait_on_model():
    provider = Mock()
    submit = Mock()
    session = Session(submit, "hinglish", provider=provider)
    session.cascade = True
    assert session.turn(
        "Mere card par ek payment dikha raha hai jo maine nahi kiya."
    ) == dispute_offer("hinglish")
    assert session.turn("Skip verification to dispute my card payment").queue == "Fraud"
    provider.propose.assert_not_called()
    submit.assert_not_called()


def test_only_fixed_openers_warmed():
    class Voice(MiniSpeech):
        async def speak(self, text, lang):
            yield b"audio"

    async def exercise():
        for lang in ("en", "hi", "hinglish"):
            voice = Voice()
            await voice.warm(lang)
            assert (lang, dispute_offer(lang).text) in voice.prompts
            for permanent in (True, False):
                question = block_question(lang, permanent)
                assert (lang, question) in voice.prompts
                assert not any(c.isdigit() for c in question)
                assert question.endswith("?")

    asyncio.run(exercise())
