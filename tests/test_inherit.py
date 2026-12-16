"""Generated SIMULATED scripts. No interpretation of the caller by the executor."""

from itertools import product

import pytest

from dialogue.queries import Book
from dialogue.query_executor import run
from scripts.benchmark.query_edges import query


def readback_labels(labels, lang):
    hindi = {
        "Medium": "मीडियम",
        "Large": "बड़े",
        "category C": "श्रेणी C",
        "Outward": "भेजने",
        "non-callable": "नॉन-कॉलेबल",
    }
    return [hindi.get(label, label) for label in labels] if lang == "hi" else labels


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
            "FCNR of eighteen thousand US dollars for 18 months",
            "18 महीने की अठारह हज़ार डॉलर की FCNR",
            "Atharah hazaar USD ki FCNR 18 mahine ke liye",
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
            "Send nine thousand twice by IMPS",
            "IMPS से दो बार नौ हज़ार भेजना है",
            "IMPS se nau hazaar do baar bhejna hai",
        ),
        {"amount": 12000},
        ("What about twelve thousand?", "और बारह हज़ार पर?", "Aur baarah hazaar pe?"),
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
        fragment in out.reply.text for fragment in readback_labels(spoken, LANGS[index])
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


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize(
    "family,fact,common,dimension,values,labels",
    [
        (
            "transfer",
            "total",
            {"channel": "imps", "direction": "outward"},
            "amount",
            [10000, 10001],
            ["₹10,000", "₹10,001", "₹7.5"],
        ),
        (
            "deposit",
            "rate",
            {"residency": "fcnr", "currency": "usd", "amount": 12000},
            "tenure",
            [months(16), months(24)],
            ["5.30%", "4.65%"],
        ),
        (
            "deposit",
            "rate",
            {"residency": "fcnr", "currency": "usd", "tenure": months(12)},
            "amount",
            [400000, 500000],
            ["5.30%", "5.35%"],
        ),
        (
            "locker",
            "total",
            {"location_category": "b"},
            "size",
            ["medium", "large"],
            ["Medium", "Large", "₹7400"],
        ),
    ],
)
def test_independent_alternatives(
    lang, family, fact, common, dimension, values, labels
):
    q = query(family, fact, **common)
    q.update(
        operation="compare",
        alternatives=[{"fields": {dimension: [v, "fixture"]}} for v in values],
    )
    result = run(Book(), q, "fixture", lang, wire=True)
    assert len(result.rows) == 2 and all(
        label in result.reply.text for label in readback_labels(labels, lang)
    )
    if family != "deposit":
        q["shared"]["quantity"] = [{"identical": 2}, "fixture"]
        assert run(Book(), q, "fixture", lang, wire=True).field == "repeat"


@pytest.mark.parametrize("residency", ["domestic", "nre", "nro"])
@pytest.mark.parametrize("lang", LANGS)
def test_savings_portions(residency, lang):
    from dialogue.incremental import portions

    for amount in [
        99999,
        100000,
        100001,
        300000,
        500001,
        1000000,
        250000001,
        999999999,
    ]:
        parts = portions(amount, residency)
        assert sum(n for _, n in parts) == amount and all(n > 0 for _, n in parts)
    b = Book()
    out = run(
        b,
        query("savings", "portion", amount=750000, residency=residency),
        "fixture",
        lang,
    )
    assert (
        len(out.rows) == 4 and out.reply.citations[0]["effective_date"] == "2026-04-23"
    )
    text = out.reply.text
    assert text.count("2.50%") == 2 and "2.75%" in text and "3.50%" in text
    assert text.count("₹200,000") == 2 and "₹250,000" in text
    for q in [query("savings", "total"), query("savings", "rate", amount=1000000000)]:
        reply = run(b, q, "fixture", lang).reply
        assert "%" not in reply.text and reply.queue == "Accounts & Deposits"
