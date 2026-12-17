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
