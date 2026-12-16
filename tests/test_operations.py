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
