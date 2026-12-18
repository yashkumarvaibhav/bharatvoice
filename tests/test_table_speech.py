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


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
@pytest.mark.parametrize("separator", [" ", " | ", "; ", ". ", "\n"])
def test_joined_coverage_rows(lang, separator):
    sources = tuple(approved_passages()[f"casa-t2-{i}"] for i in (1, 2))
    for rows in (
        [p["text"] for p in sources],
        ["Personal Accident Cover | Rs 2,00,000", "Air Accident Cover | Rs 5,00,000"],
    ):
        reply = render_table(
            Reply(lang, "answer", separator.join(rows), citations=sources)
        )
        assert reply.citations == sources
        assert (
            "Personal Accident Cover" in reply.text
            and "Air Accident Cover" in reply.text
        )
        assert reply.text.count("2,00,000") == reply.text.count("5,00,000") == 1
        assert "|" not in reply.text and "=" not in reply.text


def test_incomplete_cell_does_not_suppress_checked_siblings():
    text = "Feature = Fee | Gold = Rs 200 | 400 | Silver = Rs 100"
    assert spoken(text, "en") == "For Gold, Fee is Rs 200. For Silver, Fee is Rs 100."


@pytest.mark.parametrize(
    "lang,missing,offered",
    [
        ("en", "isn't mentioned for Cash Credit", "Overdraft offers"),
        ("hi", "का ज़िक्र नहीं है", "Overdraft में GST-Based Assessment मिलता है"),
        (
            "hinglish",
            "mention nahi hai",
            "Overdraft mein GST-Based Assessment milta hai",
        ),
    ],
)
def test_availability_is_distinct_from_omission(lang, missing, offered):
    text = spoken(approved_passages()["assets-t5-5"]["text"], lang)
    assert missing in text and offered in text
    assert "Not Mentioned" not in text and "Yes" not in text


def test_generic_availability():
    text = spoken(approved_passages()["casa-t23-7"]["text"], "en")
    assert text == "This product offers Free Cash Deposit."
