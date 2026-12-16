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


@pytest.mark.parametrize(
    "lang,q,rid,proposed,expected",
    [
        (
            "en",
            "AU CA revolving interest",
            "rates-5-0-28:2",
            "For {product}, the {attribute} comes to {value}.",
            "For AU CA credit card, the interest on revolving credit comes to 2.99% per month (35.88% p.a.).",
        ),
        (
            "hi",
            "रॉयल चार्टर्ड अकाउंटेंट डेबिट कार्ड पर मार्कअप",
            "rates-6-0-11:8",
            "{product} का {attribute} {value} है।",
            "Royale Chartered Accountant debit card का फ़ॉरेक्स मार्कअप 1.50% है।",
        ),
        (
            "hinglish",
            "Instant EMI conversion fee",
            "rates-5-0-34:2",
            "{product} par aapka {attribute} {value} hai.",
            "Instant EMI par aapka conversion charge ₹199 + GST har transaction par hai.",
        ),
        (
            "hi",
            "IMPS से ₹10,000 भेजने की फीस?",
            "rates-7-0-6:2",
            "{product} पर {attribute} {value} है।",
            "IMPS से ₹10,000 तक भेजने पर शुल्क ₹ 2.5 प्रति ट्रांज़ैक्शन है।",
        ),
    ],
)
def test_writer_controls_sentence_but_cannot_change_tariff(
    lang, q, rid, proposed, expected
):
    reply, diag = turn(CallState(), q, rid, lang=lang, sentences=[proposed])
    assert reply.text == expected
    assert diag["bindings"][0]["template"] == proposed
    assert not diag["conflicts"]


@pytest.mark.parametrize(
    "bad",
    [
        "For {product}, {attribute} is {value} annually.",
        "{product} charges 9.99% a year.",
        "{product} pays {value} every year for {attribute}.",
        "Haan, {product} ka {attribute} {value} hai.",
        "{product} का {attribute} {value} सालाना है।",
        "The {attribute} for {product} is {value} plus ₹999.",
        "The {attribute} for {product} is {value} per year.",
        "{product} {attribute} is {value} {value}.",
        "{product} {attribute} is {value.__class__}.",
        "For Zenith+, the {attribute} on {product} is {value}.",
        "For {product}, the {attribute} is {value} and free.",
    ],
)
def test_untrusted_words_cannot_change_value_product_or_period(bad):
    reply, diag = turn(
        CallState(),
        "AU CA revolving credit interest",
        "rates-5-0-28:2",
        sentences=[bad],
    )
    assert "2.99% per month" in reply.text and "AU CA" in reply.text
    assert (
        "Zenith" not in reply.text and "999" not in reply.text and bad not in reply.text
    )
    assert diag["bindings"][0]["template"] is None
    assert diag["conflicts"][-1]["reason"] == "unsafe_wording"


@pytest.mark.parametrize("split", [False, True])
def test_conflicting_prices_withheld_before_streaming(split):
    from voice.early import current_claim

    q = "Royale Savings debit card annual fee"
    claims = [{"row_id": "rates-6-0-5:2"}, {"row_id": "rates-6-0-14:17"}]
    groups = [[c] for c in claims] if split else [claims]
    parts = [{"type": "public", "question": q, "claims": group} for group in groups]
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    model = Model("openai")
    try:
        with patch("dialogue.generation.completion", return_value={"parts": parts}):
            (part,) = propose(model, q, "en")
    finally:
        current_claim.reset(token)
    assert part.reply.kind == "clarify" and not part.reply.queue
    assert part.reply.text.count("?") == 1 and "Royale Savings" in part.reply.text
    assert "499" not in part.reply.text and "free" not in part.reply.text.lower()
    diag = model.samples[-1]
    assert not heard and not diag["bindings"]
    assert any(c["reason"] == "conflicting_publication" for c in diag["conflicts"])


@pytest.mark.parametrize("split", [False, True])
def test_exception_is_combined_before_playback(split):
    from voice.early import current_claim

    q = "Platinum debit card annual fee and waiver?"
    base = {
        "row_id": "rates-6-0-6:1",
        "say": "For {product}, the {attribute} is {value}.",
    }
    waiver = {"row_id": "rates-6-0-6:2"}
    groups = [[base], [waiver]] if split else [[base, waiver]]
    parts = [{"type": "public", "question": q, "claims": v} for v in groups]
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    model = Model("openai")
    try:
        with patch("dialogue.generation.completion", return_value={"parts": parts}):
            (part,) = propose(model, q, "en")
    finally:
        current_claim.reset(token)
    assert heard == [part.reply.text]
    assert (
        part.reply.text
        == "For Platinum debit card, the annual fee is ₹ 499, but there's no charge for Platinum Business Current Account."
    )
    assert len(model.samples[-1]["bindings"]) == 2
    assert model.samples[-1]["conflicts"][-1]["reason"] == "published_exception"


def test_two_sentences_for_one_cell_emit_one_value():
    reply, diag = turn(
        CallState(),
        "Vetta annual fee",
        "rates-5-0-4:1",
        "rates-5-0-4:1",
        sentences=[
            "For {product}, the {attribute} is {value}.",
            "The {attribute} for {product} is {value}.",
        ],
    )
    assert len(diag["bindings"]) == 1 and reply.text.count("₹2,999") == 1
    assert diag["conflicts"][0]["reason"] == "duplicate"


def test_negative_and_relative_conditions():
    state = CallState()
    state.apply("Domestic callable FD for one year")
    for q, expected in [
        ("not callable", False),
        ("नहीं, कॉलेबल कर दो", True),
        ("without allowing early withdrawal", False),
        ("Actually I want to withdraw early", True),
    ]:
        assert state.apply(q)["callable"] == [expected]


def test_same_tenure_distinct_columns_survive_sentence_dedup():
    from dialogue.bound import index, render

    reply, diag = turn(
        CallState(),
        "Compare regular and senior domestic callable FD rates for 3 years",
        "rates-2-0-14:1",
        "rates-2-0-14:2",
    )
    assert len(diag["bindings"]) == 2
    for b in diag["bindings"]:
        assert render(index()[0][b["row"]], "en") in reply.text
    assert "0.5 percentage points" in reply.text


def test_comparison_does_not_overwrite_previous_product():
    state = CallState()
    turn(state, "Gold debit card annual charge?", "rates-6-0-7:1")
    q = "If I switch to RuPay Platinum how much more is that?"
    claim = {
        "question": q,
        "type": "public",
        "operation": "difference",
        "claims": [{"row_id": rid} for rid in ("rates-6-0-7:1", "rates-6-0-9:1")],
    }
    with patch("dialogue.generation.completion", return_value={"parts": [claim]}):
        reply = propose(Model("openai"), q, "en", history=state)[0].reply
    assert (
        "Gold" in reply.text and "RuPay Platinum" in reply.text and "₹150" in reply.text
    )


@pytest.mark.parametrize(
    "rid,required",
    [
        ("casa-p359:1", ("debit card", "per day", "2,00,000")),
        ("assets-t9-3:1", ("within 90 days", "1.5%")),
        (
            "rates-3-0-17:1",
            ("at least 1 year but less than 2 years", "GBP", "per annum"),
        ),
        ("rates-3-1-6:1", ("floating-rate", "22%")),
    ],
)
def test_slots_keep_full_basis(rid, required):
    from dialogue.bound import index, render

    text = render(index()[0][rid], "en", "For {product}, the {attribute} is {value}.")
    assert all(v in text for v in required), text
