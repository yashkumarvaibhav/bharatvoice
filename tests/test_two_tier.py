"""D-065 mutations use published passages and synthetic caller turns."""

import pytest

from dialogue import generation
from dialogue.answers import DIGEST, approved_passages
from dialogue.evidence import check, language_ok
from dialogue.grounding import Rejected
from dialogue.llm import Model


@pytest.mark.parametrize(
    "category",
    ["Salary", "Current Account", "NRE", "Company Secretary", "Chartered Accountant"],
)
@pytest.mark.parametrize(
    "wrong", ["₹499", "₹1399", "₹499 for Savings Royale", "The fee is ₹1,399."]
)
def test_inherited_waiver(category, wrong):
    row = approved_passages()["rates-6-0-5"]
    q = f"RoyalE {category} debit card fee"
    check(q, row, row["text"], "No Fee")
    with pytest.raises(Rejected):
        check(q, row, row["text"], wrong)


@pytest.mark.parametrize("wrong", ["No Fee", "₹1399", "₹499 for Royale Salary"])
def test_savings_exception(wrong):
    row = approved_passages()["rates-6-0-5"]
    q = "Savings Royale debit card fee"
    check(q, row, row["text"], "₹499")
    with pytest.raises(Rejected):
        check(q, row, row["text"], wrong)


@pytest.mark.parametrize(
    "attribute,wrong",
    [
        ("foreclosure fee", "Processing fee up to 4%."),
        ("foreclosure charge", "Up to 4%."),
        ("pre-closure fee", "Up to 4%."),
        ("prepayment fee", "Up to 4%."),
        ("processing charges", "Up to 30%."),
        ("interest rate", "Up to 4%."),
        ("interest rate", "Processing fee up to 30%."),
        ("processing charges", "Foreclosure fee up to 4%."),
        ("late payment charge", "Up to 4%."),
    ],
)
def test_wrong_attribute(attribute, wrong):
    row = approved_passages()["rates-3-1-15"]
    check(
        "personal loan processing fee", row, row["text"], "Up to 4% with minimum ₹2000."
    )
    with pytest.raises(Rejected):
        check("personal loan " + attribute, row, row["text"], wrong)


@pytest.mark.parametrize(
    "condition,wrong",
    [
        ("i am 60", "7.10%"),
        ("i am 59", "7.60%"),
        ("papa is 65", "7.10%"),
        ("NRE", "7.10%"),
        ("NRO", "7.10%"),
        ("non-callable ₹2 crore", "7.10%"),
        ("non-callable ₹1 crore", "7.20%"),
        ("₹3 crore", "7.10%"),
        ("callable ₹2 crore", "7.20%"),
    ],
)
def test_rate_conditions(condition, wrong):
    row = approved_passages()["rates-2-0-10"]
    with pytest.raises(Rejected):
        check(condition + " FD for 15 months", row, row["text"], wrong)


def test_shortened_exception_and_tenure():
    row = approved_passages()["rates-6-0-5"]
    with pytest.raises(Rejected):
        check("royale salary debit card fee", row, "₹ 499", "₹499")
    row = approved_passages()["rates-2-0-10"]
    with pytest.raises(Rejected):
        check("FD for 16 months", row, row["text"], "7.10%")


def test_budget_boundary(monkeypatch):
    monkeypatch.delenv("KB_CACHE_TOKENS", raising=False)
    assert generation.cache_enabled()
    monkeypatch.setenv("KB_CACHE_TOKENS", str(generation.PUBLICATION[DIGEST] - 1))
    assert not generation.cache_enabled()
    monkeypatch.setenv("KB_CACHE_TOKENS", str(generation.PUBLICATION[DIGEST]))
    assert generation.cache_enabled()
    monkeypatch.setattr(generation, "DIGEST", "unmeasured")
    assert not generation.cache_enabled()


def claim(code, text):
    return {"passage_id": code, "quote": approved_passages()[code]["text"], "say": text}


@pytest.mark.parametrize("corrected", [True, False])
def test_one_retry_keeps_only_verified_claims(monkeypatch, corrected):
    calls = []
    q = "personal loan processing fee"

    def complete(_, stage, prompt, data, schema, cap):
        calls.append(data)
        assert data["mode"] == "CACHE" and prompt == generation.prefix()
        claims = [claim("rates-3-1-15", "Processing charges are up to 4%.")]
        if len(calls) == 1 or not corrected:
            claims.append(claim("rates-3-1-15", "Processing fee is 30%."))
        return {
            "parts": [
                {
                    "question": q,
                    "type": "public",
                    "status": "answered",
                    "claims": claims,
                }
            ]
        }

    monkeypatch.setattr(generation, "completion", complete)
    model = Model("openai")
    result = generation.propose(model, q, "en")
    assert len(calls) == 2 and calls[1]["failures"][0]["reason"] == "column"
    assert result[0].reply.text == "Processing charges are up to 4%."
    assert model.samples[-1]["kb_hash"] == DIGEST
    if corrected:
        assert len(result) == 1
    else:
        assert len(result) == 2 and result[-1].reply.queue == "Loans"
        assert "processing" in result[-1].reply.text


@pytest.mark.parametrize(
    "language,speech",
    [("en", "शुल्क है।"), ("hi", "The fee is ₹100 है।"), ("hinglish", "The fee is ₹100.")],
)
def test_failure_to_lock_language(language, speech):
    assert not language_ok(speech, language)


def test_one_cache_call_and_missing_question(monkeypatch):
    calls = []

    def complete(_, stage, prompt, data, *args):
        calls.append(data["mode"])
        return {
            "parts": [
                {
                    "question": "personal loan tenure",
                    "type": "public",
                    "status": "answered",
                    "language": "en",
                    "claims": [
                        claim(
                            "assets-p9",
                            "Personal loan tenure ranges from 12 months to 60 months.",
                        )
                    ],
                }
            ]
        }

    monkeypatch.setattr(generation, "completion", complete)
    parts = generation.propose(
        Model("openai"), "what is personal loan tenure? what is the card fee?", "en"
    )
    assert calls == ["CACHE"]
    assert parts[0].reply.citations and parts[1].reply.queue == "Cards"
