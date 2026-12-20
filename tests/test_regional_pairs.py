"""SIMULATED speech routing with synthetic finals. No microphone or service calls."""

import pytest

from app.languages import REGIONAL
from control.local import LocalCall, Stale
from dialogue.indic_numbers import YES
from scripts.benchmark.indic_cases import BLOCK, TRANSFER
from scripts.benchmark.regional_pairs import CHECKS, LANGS
from tests.test_live_correctness import live  # noqa: F401
from tests.test_recovery import replay  # noqa: F401


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", ["cancel", "cancel-temp"])
def test_negative_block_never_starts_verification(caller, db, lang, name):
    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    try:
        result = call.speech(call.cursor, CHECKS[name][LANGS.index(lang)])
        assert result["kind"] == "cancelled"
        assert not call.session.active and not call.binding and not call.proof
        assert not db.execute("SELECT 1 FROM card_write").fetchone()
    finally:
        call.close()


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", ["decline", "refuse"])
def test_spoken_refusal_voids_offer(replay, lang, name):  # noqa: F811
    async def scenario():
        assert (await replay.say(TRANSFER[lang]))["kind"] == "handoff"
        assert not replay.transfers()
        await replay.say(CHECKS[name][LANGS.index(lang)])
        assert not replay.call.handoff.offer
        await replay.say(YES[lang])
        assert not replay.transfers()

    replay.run(lang, scenario)


@pytest.mark.parametrize("lang", REGIONAL)
def test_only_separate_assent_accepts_spoken_offer(replay, lang):  # noqa: F811
    async def scenario():
        await replay.say(YES[lang])
        assert not replay.transfers()
        offer = await replay.say(TRANSFER[lang])
        assert offer["kind"] == "handoff" and not replay.transfers()
        await replay.say(YES[lang], score=0.2)
        assert not replay.transfers() and replay.call.handoff.offer
        assert (await replay.say(YES[lang]))["kind"] == "acknowledged"
        assert replay.transfers() == [(offer["team"],)]

    replay.run(lang, scenario)


@pytest.mark.parametrize("lang", LANGS)
def test_spoken_translation_cannot_grant_consent(replay, lang, monkeypatch):  # noqa: F811
    async def scenario():
        assert (await replay.say(TRANSFER[lang]))["kind"] == "handoff"
        monkeypatch.setattr("dialogue.indic.caller.translate", lambda *_: "yes")
        await replay.say({"gu": "શા માટે?", "pa": "ਕਿਉਂ?"}[lang])
        assert not replay.transfers() and not replay.call.handoff.offer

    replay.run(lang, scenario)


@pytest.mark.parametrize("lang", LANGS)
def test_keypad_cancellation_after_spoken_block(caller, db, lang):
    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    try:
        assert call.speech(call.cursor, BLOCK[lang])["kind"] == "verify"
        assert call.step(call.cursor, "verify", caller.entry.code)["kind"] == "confirm"
        old = call.cursor
        with pytest.raises(Stale):
            call.speech(old, YES[lang])
        assert call.step(old, "cancel")["kind"] == "cancelled"
        with pytest.raises(Stale):
            call.step(old, "confirm")
        assert not db.execute("SELECT 1 FROM card_write").fetchone()
    finally:
        call.close()


@pytest.mark.parametrize("lang", LANGS)
def test_silence_never_starts_recognition(replay, lang):  # noqa: F811
    from scripts.benchmark.pauses import SILENCE

    async def scenario():
        cursor = replay.call.cursor
        for _ in range(30):
            await replay.stream.frame(SILENCE)
        assert replay.call.cursor == cursor and replay.stream.frames is None
        assert not replay.transfers() and not replay.views and not replay.requests

    replay.run(lang, scenario)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize(
    ("name", "expected"), [("amount", "5 thousand rupees"), ("months", "18 month")]
)
def test_number_requires_exact_readback(caller, lang, name, expected):
    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    try:
        result = call.speech(call.cursor, CHECKS[name][LANGS.index(lang)])
        assert result["kind"] == "clarify"
        assert call.regional.numbers.pending == expected
        assert not call.binding and not call.proof and not call.handoff.offer
    finally:
        call.close()


@pytest.mark.parametrize("word", ["ન", "ના", "નહિ", "નહી", "નહીં"])
def test_gujarati_negation_does_not_match_a_suffix(word):
    from dialogue.indic.caller import NEG

    assert NEG.search(f"બ્લોક {word}, કરો.")
    assert not NEG.search("બેંકના પ્રતિનિધિ")
