"""SIMULATED public answer regressions."""

import pytest

from dialogue.queries import Book
from dialogue.query_executor import run


@pytest.mark.parametrize("base", [9999, 10000, 10001, 100000])
@pytest.mark.parametrize(
    "lang,phrase,delta",
    [
        ("en", "and then one rupee more than that", 1),
        (
            "en",
            "and one rupee more than that. Total for both of the two transactions?",
            1,
        ),
        ("en", "and one rupee less than that", -1),
        ("hi", "और उससे एक रुपया ज़्यादा", 1),
        ("hi", "और उससे एक रुपया कम", -1),
        ("hinglish", "aur usse ek rupaya zyada", 1),
        ("hinglish", "aur usse ek rupaya kam", -1),
        ("en", "and one rupee transfer", None),
        ("en", "and a separate ₹1 transfer", None),
        ("hi", "और अलग ₹1 भेजूँ", None),
        ("hinglish", "aur alag ₹1 transfer", None),
        ("en", "or ₹8000 then ₹1 more than that", 0),
        ("hi", "या ₹8000 और उससे एक रुपया कम", 0),
        ("hinglish", "ya ₹8000 aur usse ek rupaya zyada", 0),
    ],
)
def test_relative(base, lang, phrase, delta):
    amount = f"₹{base:,}"
    caller = f"IMPS send {amount} {phrase}"
    raw = {
        "family": "transfer",
        "operation": "compare",
        "fact": "total",
        "shared": {"channel": ["imps", "IMPS"], "direction": ["outward", "send"]},
        "alternatives": [
            {"fields": {"amount": [base, amount]}},
            {"fields": {"amount": [{"base": base, "increment": delta or 1}, phrase]}},
        ],
    }
    book = Book()
    result = run(book, raw, caller, lang, wire=True)
    if delta == 0:
        assert result.field == "amount" and result.reply.text.count("?") == 1
        return
    assert not result.field
    assert [m["amount"] for m in book.entries["transfer_1"].members] == [
        base,
        base + delta if delta else 1,
    ]
    if base == 10000 and delta == 1:
        assert result.rows == ("rates-7-0-6:2", "rates-7-0-6:3")
        assert "₹7.5" in result.reply.text
