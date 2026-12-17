"""SIMULATED multilingual regressions for short public queries."""

import pytest

from dialogue.queries import Book
from dialogue.query_executor import run


@pytest.mark.parametrize(
    "lang,base,second,n",
    [
        ("en", "one lakh", "one lakh and one rupee", 100000),
        ("en", "one lakh", "one lakh plus one", 100000),
        ("hi", "एक लाख", "एक लाख और एक रुपया", 100000),
        ("hi", "दस हज़ार", "दस हज़ार से एक रुपया ज़्यादा", 10000),
        ("hinglish", "₹10,000", "₹10,000 aur ek rupaya zyada", 10000),
    ],
)
def test_increment_is_part_of_second_principal(lang, base, second, n):
    caller = f"IMPS send {base} vs {second}"
    raw = {
        "family": "transfer",
        "operation": "compare",
        "fact": "difference",
        "shared": {"channel": ["imps", "IMPS"], "direction": ["outward", "send"]},
        "alternatives": [
            {"fields": {"amount": [n, base]}},
            {"fields": {"amount": [{"base": n, "increment": 1}, second]}},
        ],
    }
    book = Book()
    result = run(book, raw, caller, lang, wire=True)
    assert len(result.rows) == 2 and not result.field
    assert [m["amount"] for m in book.entries["transfer_1"].members] == [n, n + 1]
    raw["alternatives"][1]["fields"]["amount"] = [n, second]
    assert book.resolve(raw, caller, wire=True).members[1]["amount"] == n + 1


@pytest.mark.parametrize(
    "lang,person,product,explicit,label",
    [
        (
            "en",
            "Dad is 68",
            "an ordinary domestic FD",
            "non-senior rate",
            "senior citizen",
        ),
        (
            "hi",
            "माँ 68 साल की हैं",
            "सामान्य घरेलू एफडी",
            "सामान्य जनता की दर",
            "वरिष्ठ नागरिक",
        ),
        (
            "hinglish",
            "Papa 68 saal ke hain",
            "normal FD",
            "general public rate",
            "senior citizen",
        ),
    ],
)
@pytest.mark.parametrize("include_age", [False, True])
def test_stated_age_over_product_adjective(
    lang, person, product, explicit, label, include_age
):
    fields = {
        "tenure": [{"value": 15, "unit": "month"}, "15"],
        "customer_category": ["regular", product],
    }
    if include_age:
        fields["age"] = [68, "68"]
    raw = {"family": "deposit", "operation": "new", "fact": "rate", "shared": fields}
    result = run(Book(), raw, f"{person}. {product} 15 months", lang, wire=True)
    assert not result.field and "7.60%" in result.reply.text
    assert label in result.reply.text and "68" in result.reply.text
    fields["customer_category"] = ["regular", explicit]
    conflict = run(Book(), raw, f"{person}. {explicit} 15 months", lang, wire=True)
    assert conflict.field == "customer_category"


def test_regular_deposit_with_age_needs_only_tenure():
    raw = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {"customer_category": ["regular", "Regular"], "age": [74, "74"]},
    }
    assert (
        run(Book(), raw, "Regular domestic FD, age 74", "en", wire=True).field
        == "tenure"
    )


def test_deposit_duration_is_not_an_age():
    raw = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {"tenure": [{"value": 10, "unit": "year"}, "दस साल"]},
    }
    assert "age" not in Book().resolve(raw, "दस साल की एफडी", wire=True).members[0]


@pytest.mark.parametrize("product", ["fcnr", "nre", "nro"])
@pytest.mark.parametrize(
    "lang,term,amount,category,switch",
    [
        ("en", "two years", "thirty thousand", "regular", "domestic"),
        ("hi", "दो साल", "तीस हज़ार", "सामान्य", "घरेलू"),
        ("hinglish", "do saal", "tees hazaar", "regular", "domestic"),
    ],
)
def test_new_followup_revises_the_named_deposit(
    product, lang, term, amount, category, switch
):
    book = Book()
    raw = {"family": "deposit", "operation": "new", "fact": "rate"}
    start = {
        "residency": [product, product],
        "amount": [25000, "25000"],
        "tenure": [{"value": 18, "unit": "month"}, "18 months"],
    }
    if product == "fcnr":
        start["currency"] = ["usd", "USD"]
    first = run(
        book,
        raw | {"shared": start},
        f"{product} 25000 18 months USD"
        if product == "fcnr"
        else f"{product} 25000 18 months",
        lang,
        wire=True,
    )
    assert first.rows
    for i, (field, value, words) in enumerate(
        [
            ("tenure", {"value": 24, "unit": "month"}, term),
            ("amount", 30000, amount),
            ("customer_category", "regular", category),
        ],
        1,
    ):
        proposal = raw | {"shared": {field: [value, words]}}
        book.validate_parts([{"type": "public", "query": proposal}], words)
        result = run(book, proposal, words, lang, wire=True)
        entry = book.entries[f"deposit_{i + 1}"]
        assert entry.query.operation == "revise" and entry.query.ref == f"deposit_{i}"
        assert entry.inherited[0]["residency"] == entry.query.ref
        assert result.rows and product.upper() in result.reply.text
        if product == "fcnr":
            assert "USD" in result.reply.text
    proposal = raw | {"shared": {"tenure": [{"value": 24, "unit": "month"}, term]}}
    switched = run(book, proposal, f"{switch} {term}", lang, wire=True)
    assert switched.rows and product.upper() not in switched.reply.text
    assert book.member("deposit", "deposit_5")["residency"] == "domestic"
