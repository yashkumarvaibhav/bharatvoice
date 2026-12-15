"""D-065 mutations use published passages and synthetic caller turns."""

import pytest

from dialogue import generation
from dialogue.answers import DIGEST, approved_passages
from dialogue.cache_checks import verify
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


@pytest.mark.parametrize("survivor", [True, False])
def test_one_call_drops_only_failed_claims(monkeypatch, survivor):
    calls = []
    q = "personal loan processing fee"

    def complete(_, stage, prompt, data, schema, cap):
        calls.append(data)
        assert data["mode"] == "CACHE" and prompt == generation.prefix()
        claims = [claim("rates-3-1-15", "Processing fee is 999%.")]
        if survivor:
            claims.append(claim("rates-3-1-15", "Up to 4%."))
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
    (part,) = generation.propose(model, q, "en")
    assert len(calls) == 1
    assert model.samples[-1]["kb_hash"] == DIGEST
    assert model.samples[-1]["rejections"] == ["table_only"] * (1 + int(survivor))
    assert part.reply.queue == "Loans" and "processing" in part.reply.text
    assert not part.reply.citations and "%" not in part.reply.text


def test_legacy_column_warning_does_not_trigger_repair(monkeypatch):
    q = "personal loan processing fee"
    proposal = {
        "question": q,
        "type": "public",
        "status": "answered",
        "claims": [claim("rates-3-1-15", "Processing fee is 30%.")],
    }
    monkeypatch.setattr(generation, "completion", lambda *_: {"parts": [proposal]})
    model = Model("openai")
    (part,) = generation.propose(model, q, "en")
    assert not part.reply.citations and model.samples[-1]["rejections"] == [
        "table_only"
    ]


@pytest.mark.parametrize(
    "bad", ["₹1398", "1399%", "7.2%", "₹7.10", "24 May 2026", "23/05/2026", "₹", "%"]
)
def test_quote_quantities_and_dates(bad):
    quote = "₹1,399 at 7.10% on 24 April 2026 or 23/04/2026, May"
    row = {"text": quote, "section": ["Tariffs"]}
    verify("", row, quote, "₹१३९९ at 7.1 percent on 24 April 2026")
    with pytest.raises(Rejected):
        verify("", row, quote, bad)
    verify("", row, "₹1399", "₹1399")
    with pytest.raises(Rejected, match="span"):
        verify("", row, "₹1398", "₹1398")


@pytest.mark.parametrize("owner", ["senior", "i am 60", "पापा ६५", "68-year-old"])
def test_cached_senior_rate(owner):
    row = approved_passages()["rates-2-0-10"]
    verify(owner, row, row["text"], "7.6%")
    with pytest.raises(Rejected, match="senior"):
        verify(owner, row, row["text"], "7.10%")


@pytest.mark.parametrize(
    "category,right,wrong",
    [
        ("Salary", "No Fee", "₹499"),
        ("Savings", "₹499", "₹1399"),
        ("NRE", "No Fee", "₹1399"),
        ("Current Account", "No Fee", "₹499"),
    ],
)
def test_cached_named_exception(category, right, wrong):
    row = approved_passages()["rates-6-0-5"]
    verify(category, row, row["text"], right)
    with pytest.raises(Rejected, match="binding"):
        verify(category, row, row["text"], wrong)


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


@pytest.mark.parametrize(
    "question,body,right,wrong",
    [
        ("salary account fee", "Savings: ₹120, Salary: ₹350", "₹350", "₹120"),
        ("regular rate", "Regular: 6%, Senior: 7%", "6%", "7%"),
        ("foreclosure charge", "Processing fee 1%; Foreclosure charge 3%", "3%", "1%"),
        ("altura fee", "₹399 for Altura, ₹699 for Vetta", "₹399", "₹699"),
        (
            "रॉयल सैलरी कार्ड शुल्क",
            approved_passages()["rates-6-0-5"]["text"],
            "कोई शुल्क नहीं है।",
            "₹499 है।",
        ),
    ],
)
def test_generic_lists(question, body, right, wrong):
    row = {"section": ["Tariffs"], "text": body}
    check(question, row, body, right)
    with pytest.raises(Rejected):
        check(question, row, body, wrong)


def test_cache_language_switch(monkeypatch):
    monkeypatch.setattr(
        generation,
        "completion",
        lambda *args: {
            "parts": [
                {
                    "type": "table_lookup",
                    "question": args[3]["caller"],
                    "slots": [
                        {
                            "product": "credit card",
                            "variant": "Altura",
                            "attribute": "annual fee",
                        }
                    ],
                }
            ]
        },
    )
    from dialogue.session import Session

    s = Session(
        lambda _: pytest.fail("unexpected read"), "hi", provider=Model("openai")
    )
    s.cascade = True
    assert s.turn("What is the Altura annual fee?").language == "en"
    assert s.turn("Altura annual fee kya hai?").language == "hinglish"
    assert s.route == "writer" and s.last_public.citations


def test_prompt_key_is_versioned_and_caller_independent(monkeypatch):
    import httpx

    from dialogue import answers, writer

    requests = []
    delays = []

    def post(url, json, timeout):
        requests.append(json)
        return httpx.Response(
            429 if len(requests) == 1 else 200,
            request=httpx.Request("POST", url),
            json={
                "usage": {"prompt_tokens": 65000, "completion_tokens": 100},
                "choices": [{"finish_reason": "stop", "message": {"content": "{}"}}],
            },
        )

    model = Model("openai")
    model.validation_replay = True
    from types import SimpleNamespace

    model.client = SimpleNamespace(post=post)
    monkeypatch.setattr(writer, "sleep", delays.append)
    monkeypatch.setattr(writer.budget, "reserve", lambda *_: 1)
    monkeypatch.setattr(writer.budget, "settle", lambda *a, **kw: None)
    for caller in ("first", "second", "third"):
        if caller == "third":
            monkeypatch.setattr(answers, "DIGEST", "changed")
        writer.completion(
            model,
            "writer",
            generation.prefix(),
            {"caller": caller},
            generation.PLAN,
            1800,
        )
    a, b, c, d = [x["prompt_cache_key"] for x in requests]
    assert a == b == c and d != a and delays == [15]


def test_comparison_needs_both_labels():
    from dialogue.binding import missing_comparison

    assert missing_comparison("compare regular and senior FD", "Regular 7.10%")
    assert not missing_comparison(
        "compare regular and senior FD", "Regular 7.10%, senior 7.60%"
    )
    assert missing_comparison("minimum and maximum tenure", "Minimum 12 months.")
    assert missing_comparison("interest and processing charges", "Interest 10%.")


@pytest.mark.parametrize(
    "question,quote,right,wrong",
    [
        ("age 60", "Regular 6%, Senior 7%", "7%", "6%"),
        ("senior citizen", "6% for regular, 7% for senior", "7%", "6%"),
        ("salary account", "Savings: ₹120, Salary: ₹350", "₹350", "₹120"),
        ("altura fee", "₹399 for Altura, ₹699 for Vetta", "₹399", "₹699"),
        ("rate", "5% for one year", "five percent for 1 year", "two percent"),
        ("fee", "Annual Fee – 2,999", "2,999", "₹2,999"),
    ],
)
def test_cache_binding_and_normalisation(question, quote, right, wrong):
    row = {"section": ["Tariffs"], "text": quote}
    verify(question, row, quote, right)
    with pytest.raises(Rejected):
        verify(question, row, quote, wrong)


def test_cache_date_equivalents():
    row = {"section": ["Dates"], "text": "Effective 2026-04-23"}
    for date in ["23 Apr 2026", "२३ अप्रैल २०२६", "April 23, 2026", "23/04/2026"]:
        verify("", row, row["text"], date)
