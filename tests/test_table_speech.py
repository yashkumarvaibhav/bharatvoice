import pytest

from dialogue.answers import Reply, approved_passages
from dialogue.table_speech import render_table, spoken


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
def test_table_speech(lang):
    passages = approved_passages()
    for p in passages.values():
        if "|" in p["text"] or "=" in p["text"]:
            rendered = spoken(p["text"], lang)
            assert "|" not in rendered and "=" not in rendered
    p = passages["casa-t13-3"]
    reply = render_table(Reply(lang, "answer", p["text"], citations=(p,)))
    assert reply.citations == (p,)
    assert "Feature" not in reply.text and "8" in reply.text and "Royale" in reply.text
    assert {"hi": "नहीं", "en": "doesn't", "hinglish": "nahi"}[lang] in reply.text
    assert "Recurring Deposit" in spoken(passages["casa-t28-2"]["text"], lang)


def test_ordinary_and_mixed():
    normal = Reply("en", "answer", "There's no monthly fee.")
    assert render_table(normal) is normal
    assert (
        spoken("Feature = Lounge | Value = No. Please confirm.", "en")
        == "Value doesn't include Lounge. Please confirm."
    )
    assert "6.35%" not in spoken("12 months | 6.35% | 6.85%", "en")
