import json
from pathlib import Path

import pytest

from dialogue.generation import propose
from dialogue.recommendations import recommend

HOLDOUT = list(
    map(json.loads, Path("tests/fixtures/recs_11c.jsonl").read_text().splitlines())
)


@pytest.mark.parametrize("lang,q,product,condition,source", HOLDOUT)
def test_selection(lang, q, product, condition, source):
    reply = propose(None, q, lang)[0].reply
    assert product in reply.text
    if source:
        assert condition in reply.text
        assert source in {p["id"] for p in reply.citations}
    else:
        assert reply.kind == "clarify" and not reply.citations


@pytest.mark.parametrize(
    "q",
    [
        "Which debit card is included with Value savings?",
        "What is the best FD rate for one year?",
        "I want to invest for two years. What FD options are available?",
        "Which account variant do I have?",
        "Which card for lounge access and block my card?",
    ],
)
def test_unrelated(q):
    assert recommend(q, "en") is None


def test_missing_evidence(monkeypatch):
    monkeypatch.setattr("dialogue.recommendations.approved", lambda: False)
    reply = recommend("Which card offers lounge access?", "en")
    assert not reply.citations and "Cards" in reply.text and "Royale" not in reply.text


@pytest.mark.parametrize(
    "q",
    [
        "Which loan can help me buy a house?",
        "I need a personal loan, what rate and documents?",
        "Which loan suits a wedding?",
        "Will my actual rate depend on my profile?",
    ],
)
def test_profile(q):
    reply = recommend(q, "en")
    assert "profile" in reply.text and "quote" in reply.text
    if "documents" in q:
        assert (
            "up to 30%" in reply.text
            and "₹2,000" in reply.text
            and reply.queue == "Loans"
        )


@pytest.mark.parametrize(
    "q,lang,expected",
    [
        ("Mujhe zero balance account chahiye", "hinglish", "Digital"),
        ("मुझे लाउंज वाला कार्ड चाहिए", "hi", "5,000"),
        ("Which card offers lounge access without any spend?", "en", "Cards"),
        ("Flight lounge ke liye kaunsa card lu?", "hinglish", "1,399"),
        ("Which loan can help me renovate a house?", "en", "Improvement"),
        ("Which loan suits a wedding?", "en", "profile"),
    ],
)
def test_other_needs(q, lang, expected):
    assert expected in recommend(q, lang).text


def test_mixed_read_is_not_a_recommendation():
    assert recommend("मेरा बैलेंस कितना है और बच्चे का खाता कौन चलाता है?", "hi") is None


@pytest.mark.parametrize(
    "category,lang,q",
    list(
        map(
            json.loads,
            Path("tests/fixtures/general_11c.jsonl").read_text().splitlines(),
        )
    ),
)
def test_general_path(category, lang, q, monkeypatch):
    marker = object()
    monkeypatch.setattr("dialogue.probe.propose", lambda *args: marker)
    assert propose(None, q, lang) is marker
    assert recommend(q, lang, standalone=True) is None
