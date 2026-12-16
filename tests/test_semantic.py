"""Adversarial SIMULATED proposals, independent of recorded calls."""

from decimal import Decimal

import pytest

from dialogue.queries import Book, Invalid, Term, checked
from dialogue.query_executor import run


@pytest.mark.parametrize("lang", range(3))
@pytest.mark.parametrize(
    "key,expressions,expected",
    [
        ("tenure", ("two and a half years", "ढाई साल", "dhai saal"), 30),
        ("tenure", ("fifteen months", "सवा साल", "sawa saal"), 15),
        ("tenure", ("one and a half years", "डेढ़ साल", "dedh saal"), 18),
        ("tenure", ("twenty one months", "पौने दो साल", "paune do saal"), 21),
        ("tenure", ("half a year", "आधा साल", "adha saal"), 6),
        ("amount", ("two lakh rupees", "दो लाख रुपये", "do lakh rupaye"), 200000),
        ("amount", ("one and a half lakh", "डेढ़ लाख", "dedh lakh"), 150000),
        ("age", ("sixty five years old", "उम्र पैंसठ साल", "umar painsath saal"), 65),
        ("quantity", ("three times", "तीन बार", "teen baar"), 3),
        (
            "percentage",
            ("two and a half percent", "ढाई प्रतिशत", "dhai pratishat"),
            Decimal("2.5"),
        ),
    ],
)
def test_proposed_and_near_miss(key, expressions, expected, lang):
    text = expressions[lang]
    for n in (expected, expected + 1):
        value = (
            {"value": n, "unit": "month"}
            if key == "tenure"
            else {"identical": n}
            if key == "quantity"
            else n
        )
        assert checked("deposit", key, [value, text], text, None, wire=True) == (
            Term(expected, 0) if key == "tenure" else expected
        )
        with pytest.raises(Invalid):
            checked("deposit", key, [value, text.split()[0]], text, None, wire=True)


@pytest.mark.parametrize("words", ["two more days", "दो दिन और जोड़ें", "do din badhao"])
def test_relative_term(words):
    assert checked(
        "deposit",
        "tenure",
        [{"add": {"value": -3, "unit": "month"}}, words],
        words,
        Term(12, 0),
    ) == Term(12, 2)


@pytest.mark.parametrize("words", ["500 less", "५०० कम", "500 kam"])
def test_relative_amount(words):
    assert checked("transfer", "amount", [{"add": 501}, words], words, 10000) == 9500
    with pytest.raises(Invalid):
        checked("transfer", "amount", [{"add": 501}, words], words, None)


@pytest.mark.parametrize(
    "words", ["I am sixty five", "मेरी उम्र पैंसठ है", "meri umar 65 hai"]
)
def test_age_omission(words):
    q = {"family": "deposit", "fact": "rate", "operation": "new"}
    assert Book().resolve(q, words, wire=True).members[0]["age"] == 65


def test_multiple_terms_require_choice():
    q = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {
            "tenure": [{"unit": "month", "value": 18}, "two years or three years"]
        },
    }
    reply = run(Book(), q, "two years or three years", "en", wire=True).reply
    assert reply.text.count("?") == 1 and "%" not in reply.text
