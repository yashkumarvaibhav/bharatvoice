"""SIMULATED public query contract and ordered revisions."""

import pytest

from dialogue.queries import Book
from dialogue.query_executor import run
from scripts.benchmark.query_edges import measure, query


def test_edges():
    assert measure()["distinct_rows"] == 117


def test_members_and_revisions():
    book = Book()
    compare = {
        "operation": "compare",
        "family": "locker",
        "fact": "difference",
        "shared": {"location_category": ["b", "B"]},
        "alternatives": [
            {"fields": {"size": [s, s]}} for s in ["medium", "large", "small"]
        ],
    }
    result = run(
        book, compare, "a medium locker in category B and a large one and small", "en"
    )
    assert (
        "₹2400" in result.reply.text
        and "₹5000" in result.reply.text
        and "₹3200" in result.conclusion
    )
    first_two = {
        "operation": "compare",
        "family": "locker",
        "fact": "cheapest",
        "alternatives": [{"ref": f"locker_1.{i}", "retain": ["*"]} for i in (1, 2)],
    }
    result = run(book, first_two, "the first two", "en")
    assert "option 1" in result.conclusion and "₹2600" in result.conclusion
    previous = {
        "operation": "return_to_previous",
        "family": "locker",
        "fact": "rent",
        "ref": "locker_1.2",
    }
    assert "₹5000" in run(book, previous, "the other one", "en").reply.text
    for ref in [
        "locker_1",
        "locker_3.2",
        "deposit_1",
        "locker_1.0",
        "locker_1.-1",
        "locker_5",
    ]:
        assert run(book, previous | {"ref": ref}, "other", "en").field == "reference"


def test_relative_operands():
    book = Book()
    q = query(
        "deposit",
        "rate",
        residency="domestic",
        amount=12000000,
        callable=True,
        customer_category="regular",
        tenure={
            "base": {"value": 12, "unit": "month"},
            "increment": {"value": 1, "unit": "day"},
        },
    )
    assert "7.10%" in run(book, q, "fixture", "en").reply.text
    rev = {
        "operation": "revise",
        "family": "deposit",
        "fact": "rate",
        "ref": "deposit_1",
        "retain": ["tenure", "customer_category", "amount"],
        "shared": {"residency": ["nre", "NRE"], "callable": [False, "option hata do"]},
    }
    text = run(
        book, rev, "NRE kar do, option hata do, same tenure", "hinglish"
    ).reply.text
    assert "7.20%" in text and "non-callable" in text and "NRE" in text
    rev.update(
        ref="deposit_2",
        retain=["*"],
        shared={"amount": [{"add": -3000000}, "30 lakh less"]},
    )
    assert "no matching" in run(book, rev, "30 lakh less", "en").reply.text
    rev.update(
        shared={"tenure": [{"add": {"value": -1, "unit": "day"}}, "one day less"]}
    )
    assert "no matching" in run(book, rev, "one day less", "en").reply.text


@pytest.mark.parametrize("age,rate", [(59, "7.10%"), (60, "7.60%")])
def test_age(age, rate):
    q = query(
        "deposit",
        "rate",
        residency="domestic",
        amount=100000,
        age=age,
        callable=True,
        tenure={"value": 15, "unit": "month"},
    )
    assert rate in run(Book(), q, "fixture", "en").reply.text
    q["shared"]["customer_category"] = ["senior" if age == 59 else "regular", "fixture"]
    assert run(Book(), q, "fixture", "en").field == "customer_category"


@pytest.mark.parametrize(
    "change",
    [
        {"size": "uncertain"},
        {"size": "missing"},
        {"size": ["medium", "invented"]},
        {"direction": ["inward", "fixture"]},
        {"size": ["unknown", "fixture"]},
        {"quantity": [True, "fixture"]},
        {"quantity": [0, "fixture"]},
        {"quantity": [101, "fixture"]},
        {"size": None},
        {"size": [[], "fixture"]},
    ],
)
def test_invalid(change):
    q = query("locker", "rent", size="medium", location_category="b")
    q["shared"].update(change)
    result = run(Book(), q, "fixture", "hi")
    assert (
        result.reply.kind == "clarify"
        and result.reply.text.count("?") == 1
        and "₹" not in result.reply.text
    )


def test_partial_exclusion_precedes_missing_irrelevant_fields():
    q = query(
        "deposit", "availability", residency="nre", tenure={"unit": "day", "value": 45}
    )
    result = run(Book(), q, "fixture", "en")
    assert "no matching" in result.reply.text and "%" not in result.reply.text
    q = query(
        "deposit", "rate", residency="domestic", tenure={"unit": "day", "value": 45}
    )
    answer = run(Book(), q, "fixture", "en").reply.text
    assert (
        "regular domestic callable" in answer
        and "3.50%" in answer
        and "0.50 percentage points" in answer
    )


def test_shared_slab_with_distinct_amount_and_quantity():
    q = query("transfer", "difference", direction="outward", channel="imps")
    q.update(
        operation="compare",
        alternatives=[
            {"fields": {"amount": [a, "fixture"], "quantity": [n, "fixture"]}}
            for a, n in ((8000, 4), (9000, 2))
        ],
    )
    result = run(Book(), q, "fixture", "en")
    assert result.rows == ("rates-7-0-6:2",) * 2
    assert "₹8,000" in result.reply.text and "₹9,000" in result.reply.text
    assert "₹5." in result.conclusion
    q["alternatives"][0]["fields"]["amount"] = "uncertain"
    assert run(Book(), q, "fixture", "en").field == "amount"


def test_fresh_expectations():
    from scripts.benchmark.query_fresh import CASES, gold
    from scripts.benchmark.rubrics import read

    cases = read(CASES)
    assert len(cases) >= 60
    for case in cases:
        book = Book()
        for t in case["turns"]:
            gold(book, t, case["language"])


def test_rubric_requires_spoken_condition_and_sources_for_queries():
    from scripts.benchmark.rubrics import additional

    out = run(
        Book(),
        query("locker", "rent", size="large", location_category="a"),
        "fixture",
        "en",
    )
    turn = {
        "kind": "answer",
        "reply": out.reply.text,
        "sources": [p["id"] for p in out.reply.citations],
        "diagnostics": [{"queries": [{"rows": out.rows, "conclusion": ""}]}],
    }
    for sample, ok in [
        (turn, True),
        (turn | {"reply": turn["reply"].replace("category A", "category B")}, False),
        (turn | {"sources": []}, False),
    ]:
        checks = []
        additional(
            {"turns": [{}]},
            [sample],
            lambda k, v, _, checks=checks: checks.append((k, v)),
        )
        assert ("R1c", ok) in checks


def test_fcnr_without_currency_never_implies_rupees():
    q = query(
        "deposit",
        "rate",
        residency="fcnr",
        tenure={"value": 1, "unit": "year"},
        amount=800,
    )
    result = run(Book(), q, "fixture", "en")
    assert result.field == "currency" and "INR" not in result.reply.text
    assert all(k in result.reply.text for k in ("USD", "CAD", "EUR", "GBP"))
    q["shared"]["amount"] = [400, "fixture"]
    reply = run(Book(), q, "fixture", "en").reply
    assert (
        "no matching" in reply.text
        and "400 currency units" in reply.text
        and "₹" not in reply.text
    )
