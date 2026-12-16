"""Generated SIMULATED scripts. No interpretation of the caller by the executor."""

from itertools import product

import pytest

from dialogue.queries import Book
from dialogue.query_executor import run
from scripts.benchmark.query_edges import query


def months(n):
    return {"value": n, "unit": "month"}


LANGS = ("en", "hi", "hinglish")
SCRIPTS = [
    (
        "deposit",
        "rate",
        {
            "residency": "nro",
            "customer_category": "regular",
            "callable": False,
            "amount": 12000000,
            "tenure": months(14),
        },
        (
            "NRO regular non-callable FD, 120 lakh for 14 months",
            "NRO सामान्य नॉन-कॉलेबल एफडी, 120 लाख, 14 महीने",
            "NRO regular non-callable FD 120 lakh ki, 14 mahine",
        ),
        {"tenure": months(24)},
        ("And at 24 months?", "और 24 महीने पर?", "Aur 24 mahine pe?"),
        ("NRO", "non-callable", "₹12,000,000", "7.10%", "24"),
    ),
    (
        "deposit",
        "rate",
        {"residency": "fcnr", "currency": "usd", "amount": 18000, "tenure": months(18)},
        (
            "USD 18000 FCNR for 18 months",
            "18 महीने की 18000 डॉलर की FCNR",
            "18000 USD ki FCNR 18 mahine ke liye",
        ),
        {"tenure": months(37)},
        ("And at 37 months?", "और 37 महीने पर?", "Aur 37 mahine pe?"),
        ("FCNR", "USD 18,000", "4.30%", "37"),
    ),
    (
        "transfer",
        "total",
        {"channel": "imps", "direction": "outward", "amount": 9000, "quantity": 2},
        (
            "Send 9000 twice by IMPS",
            "IMPS से दो बार 9000 भेजना है",
            "IMPS se 9000 do baar bhejna hai",
        ),
        {"amount": 12000},
        ("What about 12000?", "और 12000 पर?", "Aur 12000 pe?"),
        ("Outward", "IMPS", "₹12,000", "₹10", "2"),
    ),
    (
        "locker",
        "total",
        {"size": "medium", "location_category": "a", "quantity": 3},
        (
            "Three medium lockers in A",
            "श्रेणी A में तीन मीडियम लॉकर",
            "A mein teen medium lockers",
        ),
        {"location_category": "c"},
        ("And in C?", "और श्रेणी C में?", "Aur category C mein?"),
        ("Medium", "category C", "₹6000", "3"),
    ),
]


@pytest.mark.parametrize(
    "script,index,op", list(product(SCRIPTS, range(3), ("new", "revise")))
)
def test_change_one_field(script, index, op):
    family, fact, base, start, change, next_turn, spoken = script
    book = Book()

    def turn(data, words, **options):
        raw = query(family, fact, **data) | options
        raw["shared"] = {k: [v, words] for k, v in data.items()}
        return run(book, raw, words, LANGS[index])

    assert turn(base, start[index]).rows
    opts = {} if op == "new" else {"ref": family + "_1", "retain": []}
    out = turn(change, next_turn[index], operation=op, **opts)
    e = book.entries[family + "_2"]
    assert (
        set(e.inherited[0])
        == book.entries[family + "_1"].members[0].keys() - change.keys()
    )
    assert set(e.inherited[0].values()) == {family + "_1"}
    assert out.reply.citations and all(
        fragment in out.reply.text for fragment in spoken
    )


def test_only_first_offer_and_explicit_reset():
    book = Book()
    q = query("deposit", "rate", tenure=months(14))
    assert "7.10%" in run(book, q, "fixture", "en").reply.text
    assert book.entries["deposit_1"].offers[0]["callable"] is True
    assert run(book, q | {"reset": {"*": "invented"}}, "fixture", "en").field
    assert run(book, q | {"reset": {"*": "fixture"}}, "fixture", "en").field
    assert not book.entries["deposit_2"].offers[0]
    assert run(book, query("deposit", "rate", amount=200000), "fixture", "en").field


def test_partial_reset_missing_and_uncertainty():
    book = Book()
    run(
        book,
        query("transfer", "fee", amount=9000, channel="imps", direction="outward"),
        "fixture",
        "en",
    )
    q = query("transfer", "fee", amount=12000)
    q["shared"]["direction"] = "missing"
    assert "IMPS" in run(book, q, "fixture", "en").reply.text
    assert (
        run(book, q | {"reset": {"channel": "fixture"}}, "fixture", "en").field
        == "channel"
    )
    assert book.entries["transfer_3"].members[0] == {
        "amount": 12000,
        "direction": "outward",
    }
    q["shared"]["direction"] = "uncertain"
    assert run(book, q, "fixture", "en").field == "direction"


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("together", [False, True])
def test_ambiguous_bases_named_once(lang, together):
    book = Book()
    options = [
        {"size": "large", "location_category": "a"},
        {"size": "medium", "location_category": "b"},
    ]
    if together:
        q = query("locker", "rent")
        q.update(
            operation="compare",
            alternatives=[
                {"fields": query("locker", "rent", **o)["shared"]} for o in options
            ],
        )
        run(book, q, "fixture", lang)
    else:
        for o in options:
            run(book, query("locker", "rent", **o), "fixture", lang)
    before = book.serial
    q = query("locker", "rent", location_category="c")
    result = run(book, q, "fixture", lang)
    assert result.field == "reference" and result.reply.text.count("?") == 1
    assert all(x in result.reply.text for x in ("LARGE", "MEDIUM")) and not result.rows
    assert before == book.serial
    assert (
        "₹4000"
        in run(
            book, q | {"operation": "revise", "ref": "locker_1.1"}, "fixture", lang
        ).reply.text
    )


def test_long_call_preserves_family_without_using_another_family():
    b = Book()
    run(
        b,
        query(
            "deposit",
            "rate",
            residency="fcnr",
            currency="usd",
            amount=18000,
            tenure=months(18),
        ),
        "fixture",
        "en",
    )
    for _ in range(15):
        run(
            b,
            query("locker", "rent", size="small", location_category="b"),
            "fixture",
            "en",
        )
    result = run(b, query("deposit", "rate", tenure=months(24)), "fixture", "en")
    assert "USD 18,000" in result.reply.text and "4.65%" in result.reply.text
    assert len(b.entries) == 12
