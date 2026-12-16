"""SIMULATED caller operations. Capture the actual checked speech callback."""

from unittest.mock import patch

import pytest

from dialogue.call_state import CallState
from dialogue.generation import propose
from dialogue.llm import Model
from dialogue.operations import Operation
from voice.early import current_claim


def spoken(q, *ids, state=None, lang="en", operation=None):
    p = {"question": q, "type": "public", "claims": [{"row_id": rid} for rid in ids]}
    if operation:
        p["operation"] = operation
    heard = []
    model = Model("openai")
    token = current_claim.set(lambda line, *_: heard.append(line))
    try:
        with patch(
            "dialogue.generation.completion", return_value={"parts": [p]}
        ) as mock:
            parts = propose(model, q, lang, history=state)
        mock.assert_called_once()
    finally:
        current_claim.reset(token)
    final = " ".join(p.reply.text for p in parts)
    assert not heard or heard == [final]
    return final, model.samples[-1]


@pytest.mark.parametrize(
    "q",
    [
        "Compare sender and recipient fees for RTGS",
        "Compare inward and outward RTGS charges",
        "RTGS charge on sending and receiving money?",
        "RTGS recipient vs sender charges",
    ],
)
def test_direction(q):
    text, diag = spoken(q, "rates-7-0-7:1", "rates-7-0-7:2")
    assert {"rates-7-0-7:1", "rates-7-0-7:2"} == {b["row"] for b in diag["bindings"]}
    assert (
        "Inward RTGS transfers is Nil" in text
        and "Outward RTGS transfers is ₹ 10 per transaction" in text
    )


@pytest.mark.parametrize(
    "sizes,ids,prices",
    [
        ("large and extra large", (9, 10), (6000, 10000, 4000)),
        ("medium and large", (7, 9), (2800, 6000, 3200)),
        ("XL vs large", (10, 9), (10000, 6000, 4000)),
    ],
)
def test_rent(sizes, ids, prices):
    rows = [f"rates-4-1-{i}:1" for i in ids]
    for proposals in (rows, rows[:1], rows[::-1], rows[:1] * 2):
        text, diag = spoken(
            f"Annual rent for {sizes} lockers in category A?", *proposals
        )
        assert rows == [b["row"] for b in diag["bindings"]]
        assert "annual rent" in text and "difference" in text
        assert all(f"₹{price}" in text for price in prices)


def test_references_and_clear():
    s = CallState()
    s.apply("Compare Altura, Zenith and Vetta")
    assert s.request.operation == Operation.COMPARE
    assert s.apply("first two")["variants"] == ["altura", "zenith"]
    assert s.apply("third option")["variants"] == ["vetta"]
    assert s.apply("go back")["variants"] == ["altura", "zenith"]
    assert s.apply("start over") == {} and not s.saved
    s.apply("Compare inward and outward RTGS")
    assert s.apply("first one")["direction"] == ["inward"]
    assert s.apply("other one")["direction"] == ["outward"]


def test_paired_dimensions():
    s = CallState()
    s.apply("Compare outward NEFT ₹2000 and IMPS ₹20000")
    a, b = s.request.alternatives
    assert s.request.shared["direction"] == ["outward"]
    assert a.conditions["channel"] == ["neft"] and a.conditions["amount"] == [2000]
    assert b.conditions["channel"] == ["imps"] and b.conditions["amount"] == [20000]


@pytest.mark.parametrize(
    "q,amount,charge,op",
    [
        ("अब रकम पचास हजार कर दें", 50000, 5, Operation.REPLACE),
        ("अब पचास हजार कर दें", 50000, 5, Operation.REPLACE),
        ("अब पचास हजार कम कर दें", 150000, 15, Operation.SUBTRACT),
        ("रकम पचास हजार और बढ़ा दें", 250000, 15, Operation.ADD),
        ("ab rakam pachaas hazaar kam karo", 150000, 15, Operation.SUBTRACT),
    ],
)
def test_amount_revision(q, amount, charge, op):
    state = CallState()
    state.apply("Outward IMPS fee on ₹2,00,000")
    assert state.frame["amount"] == [200000] == CallState().apply("₹2 lakh")["amount"]
    rid = "rates-7-0-6:3" if charge == 5 else "rates-7-0-6:4"
    text, diag = spoken(q, rid, state=state, lang="hi")
    assert state.frame["amount"] == [amount] and state.request.operation == op
    assert [b["row"] for b in diag["bindings"]] == [rid]
    assert f"₹{amount}" in text.replace(",", "") and f"₹ {charge} " in text


@pytest.mark.parametrize("keep", ["same tenure", "tenure wahi", "उसी अवधि"])
def test_confirmed(keep):
    state = CallState()
    state.apply("Regular domestic callable FD for 15 months on 1.5 crore")
    text, diag = spoken(keep, "rates-2-0-11:1", state=state)
    assert "7.10%" in text and diag["bindings"][0]["row"] == "rates-2-0-10:1"
    assert state.request.alternatives[0].status["tenure"] == "retained"
    text, _ = spoken(
        "give up the right to withdraw early", "rates-2-0-10:1", state=state
    )
    assert "7.20%" in text and "non-callable" in text
    text, _ = spoken("make that senior", "rates-2-0-10:2", state=state)
    assert "not available" in text and "%" not in text


def test_term_arithmetic():
    s = CallState()
    s.apply("FD 15 months")
    assert s.apply("one year plus one day")["tenure"] == [366]
    assert s.apply("one year and an extra day")["tenure"] == [366]
    assert s.apply("दो दिन और")["tenure"] == [368]
    assert s.apply("two more days")["tenure"] == [370]
    assert s.apply("one year plus two months")["tenure"] == [425]


@pytest.mark.parametrize(
    "lang,q,n",
    [
        ("en", "Total for two duplicate physical statements", 2),
        ("hi", "तीन डुप्लिकेट स्टेटमेंट का कुल शुल्क", 3),
        ("hinglish", "do duplicate statements ka total", 2),
    ],
)
def test_count(lang, q, n):
    rid = "rates-5-0-37:1"
    for ids in ([rid], [rid] * n):
        text, d = spoken(q, *ids, lang=lang)
        assert "₹100" in text and f"{n} × ₹100 = ₹{n * 100}" in text
        assert d["operands"] == [{"row": rid, "count": n}]


@pytest.mark.parametrize("order", ["regular and senior", "senior vs regular"])
def test_rate_delta(order):
    text, d = spoken(
        f"Compare {order} domestic callable FD rates for 15 months",
        "rates-2-0-10:1",
        "rates-2-0-10:2",
    )
    assert "0.5 percentage points" in text and "7.10%" in text and "7.60%" in text
    assert all(category in text for category in ("regular", "senior", "per annum"))
    assert len(d["bindings"]) == 2


def test_minimum_tie_sum_and_shared_id():
    q = "Which annual fee is cheapest for Altura, Altura Plus and Vetta?"
    text, d = spoken(q, "rates-5-0-4:1", "rates-5-0-2:1")
    assert all(
        s in text
        for s in ["₹199", "₹499", "₹2,999", "Altura credit card has the lowest"]
    )
    text, _ = spoken(
        "Which is cheapest Xcite Ace or Xcite Ultra annual fee?",
        "rates-5-0-9:1",
        "rates-5-0-10:1",
    )
    assert "tie" in text and "Ace" in text and "Ultra" in text
    text, _ = spoken(
        "Total annual fee for Altura, Altura Plus and Vetta?", "rates-5-0-4:1"
    )
    assert "₹3697" in text
    text, d = spoken("Total outward IMPS fees on ₹20,000 and ₹40,000", "rates-7-0-6:3")
    assert (
        len(d["bindings"]) == 2
        and "₹10" in text
        and "20,000" in text
        and "40,000" in text
    )


def test_mismatched_basis_and_threshold():
    from dialogue.bound import derived, index

    r = index()[0]["rates-5-0-34:2"]
    for changed in (
        {"display_text": "₹199 per transaction"},
        {"display_text": "₹199 + GST per month"},
        {"conditions": {"currency": "usd"}},
        {"unit": "%"},
    ):
        assert not derived([r, r | changed], "total", {}, "en", "sum")
    for n, word in [(999, "below"), (1000, "meets")]:
        text, _ = spoken(
            f"Does ₹{n} meet the minimum deposit for an FD?", "casa-t28-1:1"
        )
        assert word in text


def test_dated_balance_precedes_undated_quarterly_prose():
    from dialogue.answers import approved_passages

    q = "What is the minimum balance for Swadesh savings?"
    p = approved_passages()["casa-t9-1"]
    claims = [
        {"passage_id": p["id"], "quote": p["text"], "say": p["text"]},
        {"row_id": "casa-t10-1:1"},
    ]
    with patch(
        "dialogue.generation.completion",
        return_value={"parts": [{"type": "public", "question": q, "claims": claims}]},
    ):
        reply = propose(Model("openai"), q, "en")[0].reply
    assert (
        "5,000 AMB" in reply.text
        and "AQB" not in reply.text
        and "10,000" not in reply.text
    )
    assert all(p["effective_date"] for p in reply.citations)


def test_eligibility_and_waiver_limits():
    from dialogue.answers import approved_passages
    from dialogue.bound import derived, index
    from dialogue.calculation import eligibility

    rule = approved_passages()["casa-p431"]
    assert "is met" in eligibility(rule, "age 17", "en")
    assert "not met" in eligibility(rule, "age 18", "en")
    waiver = index()[0]["casa-t4-2:1"]
    assert "waived" in derived([waiver], "with an active farm loan at AU", {}, "en")
    assert not derived([waiver], "without an active farm loan at AU", {}, "en")


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
@pytest.mark.parametrize(
    "rid,phrases,required",
    [
        (
            "rates-1-1-11:2",
            (
                "Women savings core minimum balance",
                "महिला बचत कोर न्यूनतम बैलेंस",
                "women savings core ka minimum balance",
            ),
            ("5,000", "AMB"),
        ),
        (
            "rates-2-0-10:2",
            (
                "senior domestic FD 15 months",
                "वरिष्ठ घरेलू एफडी 15 महीने",
                "senior FD pandrah mahine",
            ),
            ("7.60%",),
        ),
        (
            "rates-3-0-17:1",
            ("GBP FCNR one year", "GBP FCNR एक साल", "GBP FCNR ek saal"),
            ("5.00%", "GBP"),
        ),
        (
            "rates-4-0-6:1",
            ("used car loan rate", "पुरानी कार लोन दर", "purani car loan ka rate"),
            ("26%",),
        ),
        (
            "rates-4-1-10:1",
            (
                "XL category A locker",
                "श्रेणी ए एक्स्ट्रा लार्ज लॉकर",
                "category A XL locker ka kiraya",
            ),
            ("10000",),
        ),
        (
            "rates-5-0-3:1",
            (
                "Altura Plus annual fee",
                "अल्टुरा प्लस सालाना शुल्क",
                "Altura Plus ki annual fee",
            ),
            ("499",),
        ),
        (
            "rates-6-0-7:1",
            (
                "Gold debit card annual fee",
                "गोल्ड डेबिट कार्ड सालाना शुल्क",
                "gold debit card ka annual fee",
            ),
            ("349",),
        ),
        (
            "rates-7-0-7:2",
            ("RTGS sender fee", "आरटीजीएस भेजने का शुल्क", "RTGS bhejne ka charge"),
            ("10", "RTGS"),
        ),
        (
            "mf-p14:1",
            (
                "mutual fund minimum investment",
                "म्यूचुअल फंड न्यूनतम निवेश",
                "mutual fund mein minimum investment",
            ),
            ("100", "certain schemes"),
        ),
    ],
)
def test_families_through_speech(lang, rid, phrases, required):
    q = phrases[("en", "hi", "hinglish").index(lang)]
    text, d = spoken(q, rid, lang=lang)
    assert all(v in text for v in required), text
    assert [b["row"] for b in d["bindings"]] == [rid]


def test_unrecognized_modifier_cannot_collapse_an_option():
    q = "Compare rent for large vs jumbo lockers in category A"
    with patch(
        "dialogue.generation.completion",
        return_value={
            "parts": [
                {
                    "question": q,
                    "type": "public",
                    "claims": [
                        {"row_id": i} for i in ("rates-4-1-9:1", "rates-4-1-10:1")
                    ],
                }
            ]
        },
    ):
        answers = propose(Model("openai"), q, "en")
    assert sum(p.reply.text.count("?") for p in answers) == 1


def test_new_dimensions_and_minimum():
    s = CallState()
    assert s.apply("FD 1 year + 1 day")["tenure"] == [366]
    assert s.apply("increase tenure by two months")["tenure"] == [426]
    assert s.apply("Category A and B large lockers")["location_category"] == ["a", "b"]
    assert s.apply("compare outward NEFT on 2 lakh and 50 thousand")["amount"] == [
        200000,
        50000,
    ]
    text, _ = spoken("FCNR USD 499 for one year", "rates-3-0-15:1")
    assert "not available" in text and "%" not in text


@pytest.mark.parametrize(
    "source,target,expected", [(1, "NRO", (4, 5)), (4, "NRE", (1, 2))]
)
def test_uniform_tariff_keeps_both_branch_labels(source, target, expected):
    text, diag = spoken(
        f"{target} current account minimum balance", f"rates-1-2-5:{source}"
    )
    assert target in text and "urban" in text and "core" in text and "5,000" in text
    assert [b["row"] for b in diag["bindings"]] == [
        f"rates-1-2-5:{i}" for i in expected
    ]
