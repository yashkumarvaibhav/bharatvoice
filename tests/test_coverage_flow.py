"""SIMULATED references, agenda coverage and final playback."""

from unittest.mock import patch

import pytest

from control.local import LocalCall
from dialogue.cache_writer import public_only
from dialogue.llm import Model
from tests.test_binding import draft
from voice.early import current_claim


@pytest.fixture
def call(caller):
    c = LocalCall(caller.control, caller.entry.customer_id, "en")
    c.session.cascade = True
    c.session.provider = Model("openai")
    yield c
    c.close()


@pytest.mark.parametrize(
    "q",
    [
        "What is that card's annual fee?",
        "us card ki annual fee?",
        "उस कार्ड का सालाना शुल्क?",
        "its annual fee?",
    ],
)
def test_public_reference(call, q):
    s = call.plan.state
    s.apply("Vetta credit card")
    with patch(
        "dialogue.generation.completion",
        return_value={"parts": [draft(q, "rates-5-0-2:1")]},
    ) as mock:
        result = call.step(call.cursor, "turn", q)
        assert result["kind"] == "answer" and "2,999" in result["text"]
        s.apply("compare Vetta and Altura")
        view = call.step(call.cursor, "turn", q)
        assert (
            view["kind"] == "clarify"
            and "₹" not in view["text"]
            and view["text"].count("?") == 1
        )
        mock.assert_called_once()


def test_owner_and_currency_boundary(call):
    with patch("dialogue.generation.completion", side_effect=AssertionError):
        view = call.step(call.cursor, "turn", "Read my brother's savings balance")
        assert view["kind"] not in ("read", "verify", "answer")
    for q in ("₹2 lakh", "₹2,00,000", "₹200000"):
        assert (
            public_only("IMPS charge on " + q, planning=True)
            == "imps charge on ₹2 lakh"
        )
    for q in (
        "my account number 123456789",
        "card ending 1234",
        "my balance is ₹200000",
        "IMPS fee for 123456",
        "my card number ₹123456",
    ):
        assert not public_only(q, planning=True)


def test_split_comparison_and_opening(call):
    q = "Which is cheaper, the annual fee for Vetta or for Altura?"
    parts = [draft("Vetta", "rates-5-0-4:1"), draft("Altura", "rates-5-0-2:1")]
    heard = []
    token = current_claim.set(lambda line, *_: heard.append(line))
    try:
        with patch("dialogue.generation.completion", return_value={"parts": parts}):
            result = call.step(call.cursor, "turn", q)
    finally:
        current_claim.reset(token)
    assert result["kind"] == "answer" and heard == [result["text"]]
    assert all(
        term in heard[0]
        for term in ("Altura credit card has the lowest", "₹2,999", "₹199", "₹2800")
    )
    assert len(result["outcomes"]) == 2
    assert all(e["state"] == "answered" for e in result["outcomes"])


def test_mixed_read_public_order(call, caller):
    q = "Check my primary savings balance and what is the Vetta annual fee?"
    with patch(
        "dialogue.generation.completion",
        return_value={"parts": [draft("Vetta annual fee", "rates-5-0-4:1")]},
    ) as mock:
        first = call.step(call.cursor, "turn", q)
        assert first["kind"] == "verify" and "₹2,999" in first["text"]
        last = call.step(call.cursor, "verify", caller.entry.code)
        assert last["kind"] == "read" and all(
            x["state"] == "answered" for x in last["outcomes"]
        )
        mock.assert_called_once()


def test_acknowledgement_records_chosen_team_and_each_specialist(call):
    q = "What is the loan rescheduling deadline and how many reward points are earned on fuel?"
    parts = [
        {"type": "not_in_kb", "question": v, "team": "General"}
        for v in q.split(" and ")
    ]
    with patch("dialogue.generation.completion", return_value={"parts": parts}):
        view = call.step(call.cursor, "turn", q)
        assert view["kind"] == "clarify" and "Which team" in view["text"]
        receipt = call.step(call.cursor, "turn", "Cards")
    assert receipt["team"] == "Cards" and len(receipt["summary"]) == 2
    assert {e["specialist"] for e in receipt["outcomes"]} == {"Loans", "Cards"}
    assert all(
        e["team"] == "Cards" and e["state"] == "transferred"
        for e in receipt["outcomes"]
    )


def test_mixed_outage_keeps_both_public_failures_and_verified_read(call, caller):
    from dialogue.grounding import Rejected

    q = "How much is the Vetta annual fee, check my primary savings balance and what is the home loan rate?"
    with patch(
        "dialogue.generation.completion", side_effect=Rejected("no usable response")
    ) as writer:
        view = call.step(call.cursor, "turn", q)
        assert view["kind"] == "verify" and not view["team"]
        result = call.step(call.cursor, "verify", caller.entry.code)
        assert result["protected_speech"] and "₹" in result["text"]
        assert [e["state"] for e in result["outcomes"]].count("answered") == 1
        assert [e.get("reason") for e in result["outcomes"]].count(
            "processing_failure"
        ) == 2
        assert result["text"].count("?") == 1
        writer.assert_called_once()
