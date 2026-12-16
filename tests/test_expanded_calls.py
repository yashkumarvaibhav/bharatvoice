"""Public scope and mixed SIMULATED plan regressions."""

import json

import pytest

from dialogue.cache_writer import public_only
from dialogue.plan_schema import Plan
from dialogue.repair import Violation, check_agenda, requested_facts
from dialogue.routing import public_scope, resolve_team
from dialogue.session import redact
from dialogue.spoken import translation
from scripts.benchmark.query_fresh import EXTRA


def test_new_scripts():
    cases = list(map(json.loads, EXTRA.read_text().splitlines()))
    assert len(cases) == 30
    assert len({c["turns"][0]["say"] for c in cases}) == 30
    for c in cases:
        turn = c["turns"][0]
        assert public_only(turn["say"], planning=True)
        Plan(parts=turn["parts"])


@pytest.mark.parametrize(
    "q,unit",
    [
        ("One year FCNR rate for $499,999?", "$"),
        ("Rate on a USD FCNR of 499,999?", "usd"),
        ("एफसीएनआर में 499,999 डॉलर पर दर क्या है?", "डॉलर"),
        ("USD 499,999 pe FCNR rate kya hai?", "usd"),
    ],
)
def test_currency_is_not_a_code(q, unit):
    text = public_only(q, planning=True)
    assert "4 lakh 99 thousand 9 hundred 99" in text and unit in text
    assert text == redact(text)
    for marker in (
        "security code",
        "account number",
        "PIN",
        "CVV",
        "OTP",
        "पासवर्ड",
        "my account ending",
    ):
        assert not public_only(marker + " " + q, planning=True)


@pytest.mark.parametrize(
    "q",
    [
        "IMPS transaction charge?",
        "लेनदेन का सामान्य शुल्क?",
        "Transaction pe penalty kitni hai?",
    ],
)
def test_charge_scope(q):
    assert public_scope(q)
    with pytest.raises(Violation):
        check_agenda([{"type": "personal", "question": q}], q)


@pytest.mark.parametrize(
    "q",
    [
        "My balance? Loan charges?",
        "मेरा बैलेंस? लोन का शुल्क?",
        "Mera balance? Loan charges?",
    ],
)
def test_dropped_public_part(q):
    with pytest.raises(Violation):
        check_agenda([{"type": "personal", "question": q.partition("?")[0]}], q)


@pytest.mark.parametrize(
    "q", ["Any waiting period?", "कितना इंतजार है?", "Kitna wait hai?"]
)
def test_local_routing_table(q):
    assert resolve_team(q, topic="insurance") == "Investments & Insurance"
    assert resolve_team(q, topic="transfer") == "Payments"
    assert resolve_team("RTGS " + q, topic="loan") == "Payments"
    assert resolve_team(q, topic="unrecognized") == "General"


def test_penalty_cannot_be_replaced_by_minimum_balance():
    with pytest.raises(Violation):
        requested_facts("Penalty percentage and cap", [{"row_id": "rates-1-1-14:1"}])
    for lang in ("hi", "hinglish"):
        text = translation("6% of AMB shortfall, maximum Rs 50.", "6%", lang)
        assert "6%" in text and "₹50" in text


def test_resume_reserves_timeouts_and_skips_complete_calls():
    from collections import Counter

    from scripts.benchmark.query_fresh import resume_calls

    cases = [{"id": 1, "turns": [{}, {}]}, {"id": 2, "turns": [{}]}]
    rows = [
        {
            "case": 1,
            "turn": i,
            "usage": {
                "nanodollars": 0,
                "unreceipted_bound": 100,
                "write_uncertainty": 0,
            },
        }
        for i in (1, 2)
    ]
    assert resume_calls(cases, rows, 50, 250, Counter(), Counter()) == cases[1:]
    with pytest.raises(RuntimeError, match="Unreconciled"):
        resume_calls(cases, rows, 50, 50, Counter(), Counter())
    with pytest.raises(RuntimeError, match="splits"):
        resume_calls(cases, rows[:1], 50, 150, Counter(), Counter())


@pytest.mark.parametrize("lang,phrase", [("hi", "न्यूनतम"), ("hinglish", "Minimum")])
def test_verified_amount_template_in_mixed_reply(lang, phrase):
    answer = translation("Minimum investment amount: Rs 2,000.", "", lang)
    assert phrase in answer and "₹2,000" in answer


def test_unanswered_public_part_is_a_repair_candidate():
    q = "Check my primary account balance? What is the deposit minimum?"
    parts = [
        {"type": "personal", "question": "Check my primary account balance"},
        {
            "type": "public",
            "question": "What is the deposit minimum",
            "status": "clarify",
        },
    ]
    with pytest.raises(Violation):
        check_agenda(parts, q)
    parts[1]["query"] = {"family": "deposit", "fact": "minimum", "operation": "new"}
    check_agenda(parts, q)
