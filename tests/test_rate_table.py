"""D-074 SIMULATED tariff publication, caller slots and boundary regressions."""

import csv
from copy import deepcopy

import pytest

from dialogue.answers import approved_passages
from dialogue.tariffs import resolve
from kb import rate_table
from kb.rate_slots import amount, callable_mode, category, direction, duration
from kb.rate_table import normalize, publication, select
from scripts.compile_rate_table import BASE, build, conflicts, validate


@pytest.mark.parametrize(
    "parse,word,expected",
    [
        (parse, word, value)
        for parse, examples in (
            (
                amount,
                [
                    ("do lakh", 200000),
                    ("दो लाख", 200000),
                    ("two lakh", 200000),
                    ("dedh crore", 15000000),
                    ("डेढ़ करोड़", 15000000),
                    ("₹10,000", 10000),
                    ("ek lakh ek rupaya", 100001),
                    ("1 lakh + 1", 100001),
                    ("one lakh and one rupee", 100001),
                    ("एक लाख एक रुपया", 100001),
                    ("1 crore 1 thousand", 10001000),
                    ("₹1,00,01,000", 10001000),
                    ("1.5 crore", 15000000),
                    ("₹99,999", 99999),
                    ("ten thousand", 10000),
                    ("पचास हजार", 50000),
                    ("₹१,००,०००", 100000),
                    ("USD 500,000", 500000),
                    ("one hundred thousand", 100000),
                    ("सवा लाख", 125000),
                    ("एक करोड़ एक हजार", 10001000),
                    ("twenty five lakh", 2500000),
                    ("एक हज़ार", 1000),
                    ("USD 499,999", 499999),
                ],
            ),
            (
                duration,
                [
                    ("365 days", 365),
                    ("366 days", 366),
                    ("1 year 1 day", 366),
                    ("12 months", 365),
                    ("12 mahine 1 din", 366),
                    ("one year and one day", 366),
                    ("सवा साल", 455),
                    ("sava saal", 455),
                    ("sawa saal", 455),
                    ("dedh saal", 545),
                    ("one and a half years", 545),
                    ("डेढ़ साल", 545),
                    ("13 mahine", 395),
                    ("thirteen months", 395),
                    ("तेरह महीने", 395),
                    ("paune do saal", 635),
                    ("एक साल एक दिन", 366),
                    ("ढाई साल", 910),
                    ("1 month 16 days", 46),
                    ("one month fifteen days", 45),
                    ("six months one day", 181),
                    ("twenty four months", 730),
                    ("36 months", 1095),
                    ("5 years", 1825),
                    ("साठ महीने", 1825),
                    ("सोलह महीने", 485),
                    ("120 months", 3650),
                    ("7 days", 7),
                ],
            ),
            (
                category,
                [
                    ("age 59", "regular"),
                    ("60 years old", "senior"),
                    ("65", "senior"),
                    ("५९", "regular"),
                    ("साठ साल पूरे", "senior"),
                    ("वरिष्ठ", "senior"),
                    ("aam", "regular"),
                    ("regular", "regular"),
                    ("sixty eight", "senior"),
                    ("non-senior", "regular"),
                ],
            ),
            (
                callable_mode,
                [
                    ("premature withdrawal allowed", True),
                    ("no premature withdrawal", False),
                    ("non-callable", False),
                    ("callable", True),
                    ("समय से पहले निकासी नहीं", False),
                    ("early withdrawal allowed", True),
                    ("नॉन कॉलेबल", False),
                ],
            ),
            (
                direction,
                [
                    ("outward", "outward"),
                    ("receive", "inward"),
                    ("bhejna", "outward"),
                    ("आवक", "inward"),
                    ("भेजना", "outward"),
                    ("incoming", "inward"),
                ],
            ),
        )
        for word, value in examples
    ],
)
def test_slot(parse, word, expected):
    assert parse(word) == expected


def test_publication_is_reproducible_and_bound(monkeypatch):
    data, sheet, mapped, excluded = build()
    assert data == publication() and len(sheet) == 198
    assert all(
        mapped[p["id"]] or p["id"] in excluded
        for p in sheet
        if any(c.isdigit() for c in p["text"])
    )
    with (BASE / "rate_table.csv").open() as file:
        assert [r["display_text"] for r in csv.DictReader(file)] == [
            r["display_text"] for r in data["rows"]
        ]
    row = next(r for r in data["rows"] if "tenure" in r["condition_sources"])
    for field in ("display_text", "conditions", "condition_sources"):
        changed = deepcopy(row)
        if field == "display_text":
            changed[field] = "99999%"
        else:
            changed[field]["tenure"] = "invented"
        with pytest.raises(ValueError):
            validate(changed, approved_passages())
    assert conflicts([row, row | {"value": 99}]) and not conflicts([row, row.copy()])
    publication.cache_clear()
    monkeypatch.setattr(rate_table, "PIN", "bad")
    with pytest.raises(ValueError):
        publication()


def find(product, attribute="rate", **conditions):
    return select(
        normalize(
            {"product": product, "attribute": attribute, "conditions": conditions}
        )
    )


@pytest.mark.parametrize(
    "tenure,money,mode,rate",
    [
        ("365 days", "two lakh", True, 6.35),
        ("366 days", "two lakh", True, 7.1),
        ("366 days", "1 crore", False, None),
        ("366 days", "1 crore 1 thousand", False, 7.2),
        ("13 months", "₹2,99,99,999", False, 7.2),
        ("13 months", "3 crore", True, None),
        ("7 days", "1 lakh", True, 3.5),
        ("6 days", "1 lakh", True, None),
        ("120 months", "two lakh", True, 6.75),
        ("120 months 1 day", "two lakh", True, None),
    ],
)
def test_fd_edges(tenure, money, mode, rate):
    hits = find(
        "fd",
        tenure=tenure,
        amount=money,
        callable=mode,
        customer_category="regular",
        residency="domestic",
    )
    assert [r["value"] for r in hits] == ([] if rate is None else [rate])


def test_distinct_cases_and_currency():
    for money, rate in [("499999", 5.3), ("500000", 5.35)]:
        assert (
            find("fcnr", amount=money, currency="USD", tenure="one year")[0]["value"]
            == rate
        )
    for rail, money, fee in [
        ("NEFT", "1 lakh", 2),
        ("NEFT", "ek lakh ek rupaya", 10),
        ("IMPS", "10000", 2.5),
        ("IMPS", "10001", 5),
        ("IMPS", "100001", 15),
    ]:
        rows = find(rail, "fee", direction="outward", amount=money)
        assert [r["value"] for r in rows] == [fee]
    for occurrence, fee in [("first", 500), ("second", 550)]:
        assert (
            find(
                "cheque return",
                "fee",
                variant="savings",
                direction="inward",
                occurrence=occurrence,
            )[0]["value"]
            == fee
        )


def test_clarify_conflict_and_delta():
    def answer(*slots):
        return resolve({"slots": list(slots)}, "public question", "en", None, {})[0]

    locker = {"product": "locker", "attribute": "rent", "size": "Small"}
    question = answer(locker)
    assert (
        question.kind == "clarify"
        and "category A" in question.text
        and "category D" in question.text
        and question.text.count("?") == 1
    )
    assert "₹1800" in answer(locker | {"location_category": "B"}).text
    conflict = answer({"product": "Gold Loan", "attribute": "processing fee"})
    assert "can't confirm" in conflict.text and not conflict.citations
    fd = {
        "product": "fd",
        "attribute": "rate",
        "residency": "domestic",
        "tenure": "one year",
        "callable": True,
    }
    result = answer(fd | {"age": 59}, fd | {"age": 60})
    assert all(x in result.text for x in ("6.35%", "6.85%", "0.5 percentage points"))


def test_public_amount_and_caller_corrections():
    from dialogue.session import redact
    from dialogue.tariffs import slots

    q = redact("NEFT outward charge on ₹1,00,001")
    case = slots(
        {
            "product": "NEFT",
            "attribute": "fee",
            "conditions": {"direction": "inward", "amount": "10000"},
        },
        q,
    )
    assert case["amount"] == 100001 and case["direction"] == "outward"
    assert select(case)[0]["value"] == 10
    with pytest.raises(ValueError):
        slots({"product": "fd", "amount": "two lakh"}, "fd for a year")
    assert not redact("account ending 123456789")
    assert not redact("otp for fee ₹10,000")


def test_fd_slot_only_and_increment():
    from dialogue.tariffs import slots

    first = slots(
        {
            "product": "fd",
            "attribute": "rate",
            "tenure": "6 months",
            "amount": "two lakh",
        },
        "regular domestic callable fd two lakh for a year",
    )
    assert select(first)[0]["value"] == 6.35
    changed = slots({}, "one more day", first)
    assert select(changed)[0]["value"] == 7.1
    senior = slots({}, "aur senior ke liye?", changed)
    assert select(senior)[0]["value"] == 7.6
    reply, _ = resolve(
        {"slots": [senior | {"tenure": "1 year 1 day"}]},
        "aur senior ke liye?",
        "hinglish",
        senior,
        {},
    )
    assert "1 saal aur 1 din" in reply.text and "7.60%" in reply.text


@pytest.mark.parametrize(
    "words",
    [
        {"product": "car", "conditions": {"vehicle": "new car"}},
        {"product": "new car loan"},
        {"product": "car", "variant": "new"},
    ],
)
def test_variant_and_condition_agree(words):
    case = normalize({"family": "loan", "attribute": "rate", **words})
    assert [r["value"] for r in select(case)] == [17]


def test_currency_minimum_and_repeated_charge():
    assert find("fcnr", "minimum deposit", currency="CAD")[0]["value"] == 500
    assert not find("fcnr", "minimum deposit", currency="JPY")
    assert (
        find(
            "cheque return",
            "fee",
            variant="current",
            direction="inward",
            occurrence="next",
        )[0]["value"]
        == 500
    )
    assert (
        find(
            "cheque return",
            "fee",
            variant="savings",
            direction="inward",
            occurrence="next",
        )[0]["value"]
        == 550
    )


def test_fragments_have_independent_predicates():
    from dialogue.completeness import sentence

    assert (
        sentence("Foreign currency accounts.")
        == "The guide lists Foreign currency accounts."
    )
    assert sentence("No collateral required.") == "No collateral is required."
    assert sentence("You can apply online.") == "You can apply online."


def test_transaction_channel_and_limit_conflict():
    query = {
        "family": "account",
        "product": "savings",
        "variant": "Swadesh",
        "attribute": "cash withdrawal limit",
    }
    ask, _ = resolve({"slots": [query]}, "cash withdrawal limit", "en", None, {})
    assert (
        ask.kind == "clarify"
        and "DEBIT CARD" in ask.text
        and "CASH TRANSACTION" in ask.text
    )
    card, _ = resolve({"slots": [query]}, "daily cash withdrawal limit", "en", None, {})
    assert "2,00,000" in card.text and "Unlimited" not in card.text
    general = select(normalize(query | {"channel": "cash transaction"}))
    assert [r["value"] for r in general] == ["Unlimited"]
    gap, _ = resolve(
        {"slots": [query | {"variant": "Vikaas", "attribute": "monthly credit limit"}]},
        "monthly credit limit",
        "en",
        None,
        {},
    )
    assert "can't confirm" in gap.text and not gap.citations


def test_savings_rate_cell_binds_variant():
    rates = [
        r
        for r in publication()["rows"]
        if r["product"] == "savings"
        and r["attribute"] == "rate"
        and "NA" != r["display_text"]
    ]
    assert len(rates) == 21
    for row in rates:
        assert row["variant"] == (
            "Ivy" if row["conditions"]["residency"] == "domestic" else "Savings"
        )
    assert len(find("savings", "rate", variant="Ivy", residency="domestic")) == 7
    assert not find("savings", "rate", variant="Royale", residency="domestic")
