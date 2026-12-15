import asyncio
import json

from dialogue import answers, public_cache
from dialogue.llm import Model
from dialogue.session import Session
from scripts.benchmark.manifest import manifest
from scripts.benchmark.packing import DEV
from voice.openai_speech import MiniSpeech
from voice.playback import sentences


def test_frozen_intents_and_replies(monkeypatch):
    import pytest

    data = manifest()
    assert json.loads(DEV.with_name("public-manifest.json").read_text()) == data
    assert 30 <= len(data["facts"]) <= 50
    for fact in data["facts"]:
        for lang, form in zip(("en", "hi", "hinglish"), fact["forms"], strict=True):
            s = Session(
                lambda _: pytest.fail("dispatch"), lang, provider=Model("openai")
            )
            s.cascade = True
            monkeypatch.setattr(
                s.provider, "propose", lambda *_: pytest.fail("private")
            )
            from kb.rate_table import tabular

            frozen = public_cache.match(form, lang)
            if any(tabular(p) for p in frozen.citations):
                # Frozen audio is still digest-checked, but the product planner
                # cannot bypass the new tariff table with a menu price.
                monkeypatch.setattr("dialogue.generation.propose", lambda *_: [])
                assert not s.turn(form).citations and s.route == "writer"
                reply = frozen
            else:
                reply = s.turn(form)
                assert s.route == "cache", form
            assert reply.text == fact["responses"][lang]
            assert [p["id"] for p in reply.citations] == [
                p["id"] for p in fact["sources"]
            ]


def test_no_adjacent_slots():
    for q in (
        "my Altura annual fee",
        "Altura annual fee waived?",
        "Altura first year annual fee",
        "Altura annual fee and GST",
        "not Altura annual fee",
        "recent charges on Altura",
        "Altura annual fee 2024",
    ):
        assert public_cache.match(q, "en") is None
    assert public_cache.match("Altura annual fee", "en") != public_cache.match(
        "Altura Plus annual fee", "en"
    )


def test_audio_only_for_checked_exact_public_reply(monkeypatch, tmp_path):
    class Fake(MiniSpeech):
        async def speak(self, text, language):
            yield b"pcm"

    async def run():
        tts = Fake(capped=True)
        await tts.warm_public("en")
        assert len(tts.public_audio) == len(public_cache.entries())
        reply = public_cache.match("Altura annual fee", "en")
        assert [c async for c in sentences(tts, reply.text, "en", public=True)] == [
            b"pcm"
        ]
        assert not tts.verified_audio(reply.text + " extra", "en")
        assert not tts.verified_audio(reply.text, "hi")
        monkeypatch.setattr(answers, "KB", tmp_path / "changed")
        assert not public_cache.match("Altura annual fee", "en")
        assert not tts.verified_audio(reply.text, "en")

    asyncio.run(run())
