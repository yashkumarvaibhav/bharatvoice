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
