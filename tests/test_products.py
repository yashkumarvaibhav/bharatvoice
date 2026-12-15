"""07b SIMULATED product routing, numeric guard and independent scoring contract."""

import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest

from dialogue.answers import answer, grounded_numbers
from dialogue.llm import Understanding
from dialogue.session import Session
from dialogue.wording import render
from scripts.benchmark.products import evaluate, matches, read, score


@pytest.mark.parametrize(
    "question,term,amount,passage",
    [
        ("Do lakh ki FD 18 mahine ka interest?", 18, 200000, "rates-2-0-11"),
        ("दो लाख की एफ.डी. सवा साल पर ब्याज?", 15, 200000, "rates-2-0-10"),
        ("FD dedh saal, teen lakh?", 18, 300000, "rates-2-0-11"),
        ("NRO fixed deposit on two lakh for nine months?", 9, 200000, "rates-2-0-26"),
    ],
)
def test_normalised_terms_skip_model(question, term, amount, passage):
    provider = Mock()
    submit = Mock()
    session = Session(submit, provider=provider)
    session.cascade = True
    reply = session.turn(question)
    assert session.fd_months == term and session.amount == ("calculation_input", amount)
    assert [p["id"] for p in reply.citations] == [passage]
    assert grounded_numbers(reply.text, reply.citations)
    provider.propose.assert_not_called()
    submit.assert_not_called()


def test_known_topic_can_fall_back_without_erasing_qualifiers():
    model = Mock()
    model.propose.return_value = Understanding(intent="public", terms="FD overdraft")
    submit = Mock()
    q = "Can I tap cash while keeping my FD intact?"
    session = Session(submit, provider=model)
    session.cascade = True
    assert "casa-p975" in {p["id"] for p in session.turn(q).citations}
    model.propose.assert_called_once()
    for extra in ("plus free insurance", "with 13% interest", "and a movie voucher"):
        declined = session.turn(q + " " + extra)
        assert (
            declined.reason == "unknown" and not declined.citations and declined.queue
        )
    submit.assert_not_called()


def test_number_rate_and_passage_scoring():
    reply = answer("one year fd", "en")
    row = {"supported": True, "key_fact": "6.35%", "passages": ["rates-2-0-9"]}
    assert score(row, reply)["answered_with_evidence"]
    assert score(row | {"passages": ["unrelated"]}, reply)["wrong_evidence"]
    for claim in (
        " Earn 12%.",
        " Earn 12 %.",
        " Earn 12 percent.",
        " Earn 6.36%.",
        " Extra ₹123.",
    ):
        changed = replace(reply, text=reply.text + claim)
        assert score(row, changed)["wrong_fact"]
        assert render(reply, claim + " {facts}") == reply
    assert not matches("4%", "14% or ₹4")
    assert matches(["4%", "2,000"], "₹2000 and 4.00%")
    assert not matches("4", "14")


def test_own_outage_scores_reproduce():
    rows = list(read(Path("bench/eval-07b/questions.jsonl")))
    report = evaluate(rows, None)
    for row in report["rows"]:
        assert row.pop("route") in {"public", "rules"}
        assert row.pop("timings_ms")["worded"] >= 0
        assert not row.pop("diagnostics")
        assert [c["id"] for c in row.pop("citations")] == row["passages"]
        row.pop("queue")
        row.pop("reason")
    assert report == json.loads(
        Path("bench/results-07b/products-offline.json").read_text()
    )
    assert not report["total"]["private_route"] and not report["total"]["wrong_fact"]
    assert report["total"]["correct_abstention"] == report["total"]["unsupported"]
