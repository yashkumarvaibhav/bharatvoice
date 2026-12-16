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
