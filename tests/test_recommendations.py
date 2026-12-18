import json
from pathlib import Path

import pytest

from dialogue.generation import propose
from dialogue.recommendations import recommend

HOLDOUT = list(
    map(json.loads, Path("tests/fixtures/recs_11c.jsonl").read_text().splitlines())
)


@pytest.mark.parametrize("lang,q,product,condition,source", HOLDOUT[::3])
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
