"""Synthetic multilingual counterexamples to the 07n planner boundary."""

import pytest

from dialogue.handles import Directory
from dialogue.queries import Book, Conflict, Invalid, Term
from dialogue.query_executor import run
from kb.compact import pack

LANGS = ("en", "hi", "hinglish")


def plan(family="deposit", fact="rate", **fields):
    return {"family": family, "fact": fact, "operation": "new", "shared": fields}


def period(n, unit="month"):
    return {"unit": unit, "value": n}


@pytest.mark.parametrize("question", ["yearly cost", "साल का खर्च", "saal ka kharcha"])
def test_unique_and_stale_handles(question):
    evidence, _ = pack([["rates-5-0-37", "rates-6-0-6"]])
    old, d = Directory(), Directory()
    for directory in (old, d):
        directory.render(evidence)

    def lookup(key, value):
        c = {key: value}
        d.decode([{"question": question, "claims": [c]}])
        return c["row_id"]

    def handle(entries, identity):
        return next(h for h, r in entries.items() if r == identity)

    pid = "rates-5-0-37"
    single = handle(d.passages, pid)
    rid = pid + ":1"
    cell = handle(d.cells, rid)
    multi = handle(d.passages, "rates-6-0-6")
    assert lookup("row_id", cell + ":1") == rid
    assert lookup("row_id", single) == lookup("passage_id", single) == rid
    assert lookup("row_id", pid) == lookup("row_id", rid) == rid
    assert lookup("row_id", multi + ":2") == "rates-6-0-6:2"
    for v in (
        multi,
        multi + ":999",
        handle(old.cells, rid) + ":1",
        handle(old.passages, pid),
        "unknown",
    ):
        with pytest.raises(Invalid):
            lookup("row_id", v)


@pytest.mark.parametrize(
    "unknown,full,part,months",
    [
        ("a baker's dozen months", "two lakh", "two", 13),
        ("तेरह मास", "दो लाख", "दो", 13),
        ("terah maas", "do lakh", "do", 13),
    ],
)
def test_unreadable_is_model_read(unknown, full, part, months):
    text = f"FD {full}, {unknown}"
    b = Book()
    q = plan(amount=[200000, part], tenure=[period(months), unknown])
    e = b.resolve(q, text, wire=True)
    assert e.members[0] == {"amount": 200000, "tenure": Term(months, 0)}
    assert e.projection()["model_read"] == [["amount", "tenure"]]
    q["shared"]["amount"] = [199999, full]
    e = b.resolve(q, text, wire=True)
    assert e.members[0]["amount"] == 200000 and e.model_read == (("tenure",),)
    q["shared"]["amount"] = [200000, "invented span"]
    with pytest.raises(Invalid):
        b.resolve(q, text, wire=True)


@pytest.mark.parametrize(
    "term,n",
    [
        ("eighteen months", 18),
        ("सवा साल", 15),
        ("ढाई साल", 30),
        ("paune do saal", 21),
        ("dedh saal", 18),
        ("sawa saal", 15),
    ],
)
def test_normalized_wins(term, n):
    e = Book().resolve(plan(tenure=[period(n + 2), term]), term, wire=True)
    assert e.members[0]["tenure"] == Term(n, 0) and not e.model_read[0]


@pytest.mark.parametrize(
    "text",
    [
        "₹9 lakh savings, the part above ₹3 lakh",
        "₹9 लाख बचत, ₹3 लाख से ऊपर",
        "₹9 lakh savings, ₹3 lakh se upar",
    ],
)
def test_savings_threshold(text):
    q = plan("savings", "portion", amount="AMOUNT_1")
    for roles in ({}, {"AMOUNT_1": "principal", "AMOUNT_2": "threshold"}):
        e = Book().resolve(q | {"amount_roles": roles}, text, wire=True)
        assert e.members[0]["amount"] == 900000
    q["shared"]["amount"] = "AMOUNT_2"
    with pytest.raises(Invalid):
        Book().resolve(q, text, wire=True)


@pytest.mark.parametrize("words", ["send by IMPS", "IMPS से भेजना", "IMPS bhejna"])
def test_examples_and_real_operands(words):
    q = plan(
        "transfer",
        "total",
        direction=["outward", words],
        channel=["imps", words],
        amount="AMOUNT_1",
        quantity=[{"identical": 2}, "twice"],
    )
    example = f"{words} ₹8,000 twice, limit ₹20,000"
    assert Book().resolve(q, example, wire=True).members[0]["amount"] == 8000
    with pytest.raises(Invalid):
        Book().resolve(q, example.replace("limit", "and"), wire=True)


@pytest.mark.parametrize(
    "lang,left,right,n",
    [
        ("en", "15 months", "15 months 1 day", 15),
        ("hi", "एक साल", "एक साल एक दिन", 12),
        ("hinglish", "ek saal", "ek saal ek din", 12),
    ],
)
@pytest.mark.parametrize("shared_span", [False, True])
def test_compound_comparison(lang, left, right, n, shared_span):
    words = left + {"en": " vs ", "hi": " और ", "hinglish": " aur "}[lang] + right
    q = plan(fact="difference") | {
        "operation": "compare",
        "alternatives": [
            {"fields": {"tenure": [period(n + 1), words if shared_span else left]}},
            {
                "fields": {
                    "tenure": [
                        {"base": period(n), "increment": period(2, "day")},
                        words if shared_span else right,
                    ]
                }
            },
        ],
    }
    b = Book()
    outcome = run(b, q, words, lang, wire=True)
    assert len(outcome.rows) == 2 and outcome.conclusion
    assert [m["tenure"] for m in b.entries["deposit_1"].members] == [
        Term(n, 0),
        Term(n, 1),
    ]
    with pytest.raises(Conflict):
        Book().resolve(plan(tenure=[period(n), words]), words, wire=True)
