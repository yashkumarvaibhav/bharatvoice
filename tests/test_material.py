"""SIMULATED published defaults and distinguishing questions."""

import pytest

from dialogue.queries import Book
from dialogue.query_executor import run
from scripts.benchmark.material_edges import measure
from scripts.benchmark.query_edges import query


def test_every_omission():
    assert measure()["total"] > 400


def test_default_is_not_caller_evidence():
    book = Book()
    q = query("deposit", "rate", tenure={"unit": "month", "value": 14})
    first = run(book, q, "fixture", "en")
    assert "regular domestic callable FD" in first.reply.text
    assert (
        "7.10%" in first.reply.text
        and "senior rate is 0.50 percentage points higher" in first.reply.text
    )
    assert set(book.entries["deposit_1"].members[0]) == {"tenure"}
    revised = {
        "family": "deposit",
        "operation": "revise",
        "fact": "rate",
        "ref": "deposit_1",
        "retain": ["*"],
        "shared": {"age": [65, "65"]},
    }
    senior = run(book, revised, "age 65", "en")
    assert "7.60%" in senior.reply.text and "7.10%" not in senior.reply.text


@pytest.mark.parametrize(
    "lang,fragment",
    [
        ("en", "sending"),
        ("hi", "आप पैसे भेज रहे हैं या आपके खाते में आ रहे हैं"),
        ("hinglish", "bhej rahe"),
    ],
)
def test_one_natural_question(lang, fragment):
    result = run(Book(), query("transfer", "fee", channel="neft"), "fixture", lang)
    assert fragment in result.reply.text and result.reply.text.count("?") == 1


def test_uncertain_column_is_not_defaulted():
    q = query("deposit", "rate", tenure={"unit": "month", "value": 15}, amount=15000000)
    q["shared"]["callable"] = "uncertain"
    result = run(Book(), q, "fixture", "en")
    assert result.field == "callable" and "withdraw early" in result.reply.text
    q["shared"]["amount"] = [200000, "fixture"]
    assert "7.10%" in run(Book(), q, "fixture", "en").reply.text
    q["shared"]["customer_category"] = "uncertain"
    assert run(Book(), q, "fixture", "en").field == "customer_category"


def test_inward_no_count_no_channel_no_fee():
    q = query("transfer", "total", direction="inward")
    q["shared"]["quantity"] = "uncertain"
    out = run(Book(), q, "fixture", "en")
    assert len(out.rows) == 3 and out.conclusion == "The total is ₹0."
    for channel in ("NEFT", "IMPS", "RTGS"):
        assert channel in out.reply.text


def test_material_usd_band_and_equal_rate_comparison():
    q = query(
        "deposit",
        "rate",
        residency="fcnr",
        currency="usd",
        tenure={"value": 1, "unit": "year"},
    )
    answer = run(Book(), q, "fixture", "en")
    assert answer.field == "amount" and "499,999" in answer.reply.text
    q["shared"].pop("tenure")
    q.update(
        operation="compare",
        fact="difference",
        alternatives=[
            {"fields": {"tenure": [{"value": v, "unit": "year"}, "fixture"]}}
            for v in (2, 3)
        ],
    )
    out = run(Book(), q, "fixture", "en")
    assert len(out.rows) == 4 and "0.35 percentage points" in out.conclusion
