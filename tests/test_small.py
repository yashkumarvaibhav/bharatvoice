"""SIMULATED caller evidence and public query regressions."""

import pytest

from dialogue.queries import Book, Term, checked
from dialogue.query_executor import run


def months(n):
    return {"value": n, "unit": "month"}


@pytest.mark.parametrize(
    "words,n",
    [
        ("ढाई साल", 30),
        ("सवा साल", 15),
        ("sawa saal", 15),
        ("डेढ़", 18),
        ("dedh saal", 18),
        ("पौने दो", 21),
        ("eighteen months", 18),
    ],
)
def test_tenure(words, n):
    assert checked("deposit", "tenure", [months(12), words], words, None) == Term(n, 0)


@pytest.mark.parametrize(
    "lang,age,amount,count,unknown",
    [
        ("en", "sixty-eight years old", "one lakh", "twice", "same as before"),
        ("hi", "अड़सठ साल", "एक लाख", "दो बार", "पहले जैसा"),
        ("hinglish", "umar 68", "ek lakh", "do baar", "pehle jaisa"),
    ],
)
def test_readable_and_opaque_fields(lang, age, amount, count, unknown):
    for key, span, value, want in [
        ("amount", amount, 90000, 100000),
        ("age", age, 58, 68),
        ("quantity", count, {"identical": 3}, 2),
    ]:
        family = "transfer" if key == "quantity" else "deposit"
        assert checked(family, key, [value, span], span, None, wire=True) == want
        assert checked(family, key, [value, unknown], unknown, None, wire=True) == (
            3 if key == "quantity" else value
        )
    book = Book()
    raw = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {
            "age": [58, age],
            "tenure": [months(15), unknown],
            "amount": [90000, amount],
        },
    }
    result = run(book, raw, f"{age} {amount} {unknown}", lang, wire=True)
    assert not result.field and "7.60%" in result.reply.text
    assert book.member("deposit", "deposit_1")["customer_category"] == "senior"


@pytest.mark.parametrize("product", ["fcnr", "nre", "nro"])
@pytest.mark.parametrize(
    "lang,tenure,amount,category",
    [
        ("en", "two years", "twenty thousand", "regular"),
        ("hi", "दो साल", "बीस हज़ार", "सामान्य"),
        ("hinglish", "do saal", "bees hazaar", "regular ke liye"),
    ],
)
def test_product_survives_proposed_defaults(product, lang, tenure, amount, category):
    book = Book()
    raw = {"family": "deposit", "operation": "new", "fact": "rate"}
    start = product + " USD" if product == "fcnr" else product
    fields = {
        "residency": [product, product],
        "tenure": [months(18), start],
        "amount": [18000, start],
    }
    if product == "fcnr":
        fields["currency"] = ["usd", "USD"]
    assert run(book, raw | {"shared": fields}, start, lang).rows
    for key, v, words in [
        ("tenure", months(24), tenure),
        ("amount", 20000, amount),
        ("customer_category", "regular", category),
    ]:
        changes = {
            key: [v, words],
            "residency": ["domestic", words],
            "currency": ["inr", words],
        }
        out = run(book, raw | {"shared": changes}, words, lang, wire=True)
        assert out.rows and product.upper() in out.reply.text
        if product == "fcnr":
            assert "USD" in out.reply.text
    switch = raw | {
        "shared": {
            "residency": ["domestic", "domestic"],
            "currency": ["inr", "INR"],
            "tenure": [months(18), "18 months"],
        }
    }
    assert (
        book.resolve(switch, "domestic INR 18 months").members[0]["residency"]
        == "domestic"
    )


@pytest.mark.parametrize(
    "lang,words,repeat",
    [
        ("en", "₹10,000 and ₹10,001", "twice"),
        ("hi", "आठ हज़ार और बीस हज़ार", "दो बार"),
        ("hinglish", "aath hazaar aur bees hazaar", "do baar"),
    ],
)
@pytest.mark.parametrize("fact", ["total", "difference"])
def test_merged_amounts(lang, words, repeat, fact):
    from dialogue.cache_writer import public_only
    from dialogue.session import redact

    caller = public_only("IMPS send " + words, planning=True)
    assert words in caller
    common = {"channel": ["imps", "imps"], "direction": ["outward", "send"]}
    raw = {
        "family": "transfer",
        "operation": "new" if fact == "total" else "compare",
        "fact": fact,
        "shared": common
        | {"amount": [8000, words], "quantity": [{"identical": 2}, words]},
    }
    book = Book()
    out = run(book, raw, caller, lang, wire=True)
    assert len(out.rows) == 2 and not out.field
    expected = [10000, 10001] if lang == "en" else [8000, 20000]
    assert [m["amount"] for m in book.entries["transfer_1"].members] == expected
    assert "₹7.5" in out.conclusion if fact == "total" else "₹2.5" in out.conclusion
    assert not redact(caller + " 123456789")
    assert not redact("OTP " + caller)
    if fact == "total":
        simple = "imps send ₹8,000"
        raw["shared"] = common | {
            "amount": [8000, "₹8,000"],
            "quantity": [{"identical": 2}, "send"],
        }
        assert run(Book(), raw, simple, lang, wire=True).field == "repeat"
        raw["shared"]["quantity"] = [{"identical": 3}, repeat]
        assert (
            "₹5" in run(Book(), raw, simple + " " + repeat, lang, wire=True).conclusion
        )
        uncertain = run(Book(), raw, caller + " " + repeat, lang, wire=True)
        assert uncertain.field == "repeat" and uncertain.reply.text.count("?") == 1


def test_public_price_format():
    from dialogue.session import redact

    assert redact("fee ₹1,00,000 and ₹2,00,00,000") == "fee ₹1 lakh and ₹2 crore"
    assert redact("fee ₹10,001 vs ₹10001") == "fee ₹10,001 vs ₹10001"
    assert not redact("account number 12345678 fee ₹10,001")


@pytest.mark.parametrize(
    "words,years",
    [("two and a half years", 2.5), ("ढाई साल", 2.5), ("sawa saal", 1.25)],
)
def test_fractional_proposal_with_readable_tenure(words, years):
    pair = [{"value": years, "unit": "year"}, words]
    assert checked("deposit", "tenure", pair, words, None, wire=True) == Term(
        int(years * 12), 0
    )
