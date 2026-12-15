from dialogue.answers import approved_passages
from dialogue.lookup import lookup
from kb.facts import table, validate


def test_fact_bindings_are_literal():
    rows = table()
    assert rows
    for row in rows:
        p = approved_passages()[row["id"]]
        assert validate(row, p) is None
    for field in ("value", "quote", "attribute", "variant", "product", "unit", "date"):
        assert validate(row | {field: "not in this document"}, p)
    assert validate(row | {"conditions": {"age": "999 years"}}, p)


def test_exact_interest_slots():
    for age, rate in [(51, "7.10%"), (70, "7.60%")]:
        answer = lookup(
            f"I am {age}, domestic callable FD rate for 15 months at ₹2 lakh?", "en"
        )
        assert rate in answer.text and "2026-04-23" in answer.text
    for q in (
        "FD rate for 15 months",
        "Senior NRE FD rate for 15 months",
        "Non-callable regular FD rate 12 months ₹3 lakh",
        "Regular FD rate for 17 months with tax benefits",
    ):
        assert lookup(q, "en") is None
