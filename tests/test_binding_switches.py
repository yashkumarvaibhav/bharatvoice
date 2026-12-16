"""SIMULATED changes of mind. Exercise actual serial proposals and row receipts."""

from unittest.mock import patch

import pytest

from dialogue.call_state import CallState
from dialogue.generation import propose
from dialogue.llm import Model


def turn(state, q, *ids, lang="en", sentences=()):
    claims = [
        {"row_id": rid, **({"say": sentences[i]} if sentences else {})}
        for i, rid in enumerate(ids)
    ]
    draft = {"parts": [{"question": q, "type": "public", "claims": claims}]}
    model = Model("openai")
    with patch("dialogue.generation.completion", return_value=draft) as mock:
        result = propose(model, q, lang, history=state)
    mock.assert_called_once()
    return result[0].reply, model.samples[-1]


@pytest.mark.parametrize(
    "turns",
    [
        [
            ("Royale debit card forex markup?", "rates-6-0-11:6"),
            ("और सीए वाले पर?", "rates-6-0-11:8"),
            ("Company secretary instead?", "rates-6-0-11:9"),
            ("base version please", "rates-6-0-11:6"),
        ],
        [
            ("रॉयल डेबिट कार्ड का सालाना शुल्क", "rates-6-0-5:1"),
            ("सैलरी वाला", "rates-6-0-5:6"),
            ("NRE variant", "rates-6-0-5:5"),
            ("चार्टर्ड अकाउंटेंट", "rates-6-0-5:3"),
            ("कंपनी सचिव", "rates-6-0-5:4"),
        ],
        [
            ("Xpress EMI conversion fee?", "rates-5-0-34:1"),
            ("Instant instead?", "rates-5-0-34:2"),
            ("और एक्सप्रेस वाला?", "rates-5-0-34:1"),
            ("इंस्टेंट पर कितना?", "rates-5-0-34:2"),
        ],
        [
            ("IMPS outward on ₹10,000", "rates-7-0-6:2"),
            ("एक रुपया और भेजें तो?", "rates-7-0-6:3"),
            ("ek rupaya kam", "rates-7-0-6:2"),
            ("a thousand more", "rates-7-0-6:3"),
            ("reverse direction", "rates-7-0-6:1"),
            ("अब बाहर भेजूँ तो", "rates-7-0-6:3"),
        ],
        [
            ("Regular callable domestic FD 15 months 1.5 crore", "rates-2-0-10:1"),
            ("No early withdrawal allowed", "rates-2-0-10:3"),
            ("नहीं, अब कॉलेबल कर दें", "rates-2-0-10:1"),
            ("नॉन कॉलेबल", "rates-2-0-10:3"),
        ],
        [
            ("Zenith annual fee", "rates-5-0-5:1"),
            ("Plus wala?", "rates-5-0-6:1"),
            ("base instead", "rates-5-0-5:1"),
        ],
    ],
)
def test_keep_selected_row(turns):
    state = CallState()
    for q, rid in turns:
        reply, diag = turn(state, q, rid)
        assert reply.kind == "answer", (q, reply.text, diag)
        assert [
            (b["requested"], b["row"], b["corrected"]) for b in diag["bindings"]
        ] == [(rid, rid, False)], (q, state.frame)


def test_resolved_relative_amounts():
    state = CallState()
    for text, value in [
        ("IMPS ₹10,000", 10000),
        ("एक रुपया और भेजें तो?", 10001),
        ("a thousand more", 11001),
        ("subtract one rupee", 11000),
        ("ek rupaya aur", 11001),
        ("actually ₹5 thousand", 5000),
    ]:
        assert state.apply(text)["amount"] == [value]


def test_historical_mismatch_is_diagnostic_only():
    state = CallState()
    state.apply("Xpress EMI conversion")
    reply, diag = turn(state, "what about its alternative?", "rates-5-0-34:2")
    assert "₹199" in reply.text and "1%" not in reply.text
    assert diag["conflicts"][0]["decision"] == "kept"
    assert diag["bindings"][0]["corrected"] is False


def test_current_age_is_authoritative_but_ambiguity_never_substitutes():
    state = CallState()
    reply, diag = turn(
        state, "Domestic callable FD 14 months, depositor is 68", "rates-2-0-10:1"
    )
    assert "7.60%" in reply.text and diag["conflicts"][0]["decision"] == "corrected"
    reply, diag = turn(CallState(), "senior FD rate?", "rates-2-0-10:1")
    assert (
        reply.kind == "clarify" and reply.text.count("?") == 1 and " or " in reply.text
    )
    assert not diag["bindings"] and diag["conflicts"][0]["decision"] == "clarify"
