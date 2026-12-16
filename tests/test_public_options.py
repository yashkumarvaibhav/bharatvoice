"""Bounded SIMULATED public sets, through the compact writer."""

import json

import pytest

from dialogue.generation import propose
from dialogue.llm import Model
from dialogue.queries import Book
from dialogue.query_executor import run
from kb import compact
from tests.test_cache_stream import fake


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
@pytest.mark.parametrize(
    "questions,axis,ids,prices",
    [
        (
            [
                "Value Salary debit card renewal charges?",
                "वैल्यू सैलरी डेबिट कार्ड के नवीनीकरण का शुल्क?",
                "Value Salary debit card ka renewal charge?",
            ],
            "specific",
            ["rates-6-0-8:3"],
            ["349"],
        ),
        (
            [
                "Value Salary debit card free forever or initially?",
                "वैल्यू सैलरी डेबिट कार्ड हमेशा मुफ्त है या शुरू में?",
                "Value Salary debit card hamesha free hai ya shuru mein?",
            ],
            "occurrence",
            ["rates-6-0-8:3"],
            ["349"],
        ),
        (
            [
                "Inward cheque return fee for savings?",
                "बचत खाते में आवक चेक वापसी का शुल्क?",
                "Savings inward cheque return ki fee?",
            ],
            "occurrence",
            ["rates-7-0-9:2"],
            ["500", "550"],
        ),
        (
            [
                "Outward cheque returns for savings and current accounts?",
                "बचत और चालू खातों में जावक चेक वापसी?",
                "Savings aur current account mein outward cheque return?",
            ],
            "variant",
            ["rates-7-0-9:1", "rates-7-0-10:1"],
            ["200", "100"],
        ),
    ],
)
def test_option_readback(monkeypatch, lang, questions, axis, ids, prices):
    monkeypatch.setattr(compact, "retrieve_compact", lambda *_: ("KB", ["assets-p9"]))
    q = questions[["en", "hi", "hinglish"].index(lang)]
    fake(
        monkeypatch,
        [
            json.dumps(
                {
                    "parts": [
                        {
                            "type": "public",
                            "question": q,
                            "answer": {
                                "scope": axis,
                                "claims": [{"row_id": rid} for rid in ids],
                                "operation": "",
                            },
                        }
                    ]
                }
            )
        ],
    )
    model = Model("openai")
    model.knowledge_mode = "compact"
    model.kb_dsn = "test"
    reply = propose(model, q, lang)[0].reply
    assert reply.kind == "answer" and "?" not in reply.text
    assert len(model.samples[-1]["bindings"]) == 2 and reply.citations
    assert all(p in reply.text for p in prices)
    if len(prices) == 1:
        assert any(v in reply.text for v in ["zero", "शून्य"])
    assert reply.text.count("।" if lang == "hi" else ".") == 1


@pytest.mark.parametrize(
    "lang,span",
    [("en", "both directions"), ("hi", "दोनों तरफ"), ("hinglish", "dono taraf")],
)
def test_broad_is_not_missing(lang, span):
    q = {
        "family": "transfer",
        "operation": "new",
        "fact": "fee",
        "shared": {"channel": ["rtgs", span], "direction": ["all", span]},
    }
    assert len(run(Book(), q, span, lang).rows) == 2
    del q["shared"]["direction"]
    assert run(Book(), q, span, lang).field == "direction"
    q.update(family="locker", fact="rent", shared={"size": ["all", span]})
    assert run(Book(), q, span, lang).field == "size"


def test_three_and_four_choices():
    from dialogue.options import choices

    group = choices([{"row_id": "rates-5-0-28:1"}], {}, "variant")
    assert len(group) == 3
    assert len(choices([{"row_id": "rates-5-0-13:1"}], {}, "variant")) > 3
    assert not choices(
        [{"row_id": "rates-7-0-9:2"}, {"row_id": "rates-7-0-10:1"}], {}, "variant"
    )


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
def test_two_prices_do_not_authorize_an_unrequested_delta(lang):
    q = {
        "family": "locker",
        "operation": "compare",
        "fact": "rent",
        "shared": {"location_category": ["a", "A"]},
        "alternatives": [
            {"fields": {"size": [size, size]}} for size in ("large", "medium")
        ],
    }
    out = run(Book(), q, "A large medium", lang)
    assert len(out.rows) == 2 and not out.conclusion
    total = run(Book(), q | {"fact": "total"}, "A large medium", lang)
    assert "₹8800" in total.conclusion
