"""Offline rendering and public boundary checks using synthetic inputs only."""

import json
from types import SimpleNamespace

import pytest

from app.languages import REGIONAL, RUPEE
from dialogue.answers import approved_passages, grounded_numbers
from dialogue.indic import translation
from dialogue.indic.catalogue import COPY, catalogue
from dialogue.indic.personal import change, read
from dialogue.indic.phrases import APPLIED, CONFIRM, MONTHS
from dialogue.indic_numbers import WORDS
from dialogue.recommendations import EN, SOURCES
from voice.offline import spoken_numbers


@pytest.mark.parametrize("lang", REGIONAL)
def test_catalogue(lang):
    assert COPY.keys() == EN.keys()
    for key in COPY:
        sources = [approved_passages()[x] for x in SOURCES.get(key, "").split()]
        text = catalogue(key, lang, "General")
        assert text != EN[key] and grounded_numbers(text, sources)
        assert sorted(translation.NUMBER.findall(text)) == sorted(
            translation.NUMBER.findall(EN[key])
        )


@pytest.mark.parametrize("lang", REGIONAL)
def test_private_speech(lang):
    sentence = read(
        "Account ending 0001 has ₹9,46,213. Your EMI of ₹2,345 is scheduled for 12 July 2026. On 4 July 2026, ₹786 was credited to your account for UPI.",
        lang,
    )
    assert all(
        x in sentence
        for x in ["₹9,46,213", "0001", "₹2,345", "₹786", MONTHS[lang].split()[6]]
    )
    audio = spoken_numbers(sentence, lang)
    assert "946213 " + RUPEE[lang] in audio and "2026" in audio and "0001" not in audio
    assert WORDS[lang].split()[0] in audio
    for a in [
        "temporary_block",
        "permanent_block",
        "unblock",
        *(v + "_" + c for v in ("enable", "disable") for c in ("pos", "atm", "ecom")),
    ]:
        confirm = change(lang, a, "0012")
        assert (
            CONFIRM[lang] in confirm
            and "0012" in confirm
            and APPLIED[lang] not in confirm
        )
        assert APPLIED[lang] in change(lang, a, "0012", True)


def test_translated_figure_drift_fails_closed(monkeypatch):
    model = SimpleNamespace(samples=[])
    monkeypatch.setattr(translation.budget, "reserve", lambda *a: 1)
    monkeypatch.setattr(translation.budget, "settle", lambda *a, **kw: 10)

    def fake(*args):
        return json.dumps({"text": "সর্বনিম্ন ₹1,300"}), {
            "prompt_tokens": 60,
            "completion_tokens": 10,
        }

    monkeypatch.setattr(translation, "receive", fake)
    assert not translation.translate(
        model, "bn", "Minimum ₹10", sources=[approved_passages()["rates-5-0-29"]]
    )
