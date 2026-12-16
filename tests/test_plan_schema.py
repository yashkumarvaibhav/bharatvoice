"""SIMULATED planner schema and stable prefix, without an inference request."""

import json

import pytest
from pydantic import ValidationError

from dialogue.cache_writer import parse
from dialogue.generation import propose
from dialogue.llm import Model
from dialogue.plan_schema import Plan, response_format
from dialogue.probe import COMPACT_SYSTEM
from dialogue.queries import Book
from kb import compact
from tests.test_cache_stream import fake


def test_all_schema_objects_closed_and_required():
    def check(n):
        if isinstance(n, list):
            for obj in n:
                check(obj)
        if not isinstance(n, dict):
            return
        if n.get("type") == "object":
            assert n["additionalProperties"] is False
            assert set(n["properties"]) == set(n["required"])
        for child in n.values():
            check(child)

    check(response_format()["json_schema"]["schema"])


@pytest.mark.parametrize(
    "lang,words",
    [
        ("en", "And six months?"),
        ("hi", "और छह महीने?"),
        ("hinglish", "Aur chhe mahine?"),
    ],
)
def test_closed_queries(lang, words):
    lookup = {
        "family": "deposit",
        "fact": "rate",
        "request": {
            "new": [
                {
                    "name": "tenure",
                    "value": {"value": 6, "unit": "month"},
                    "evidence": words,
                }
            ]
        },
    }
    parts = [
        {"type": "public", "question": words, "answer": lookup},
        {"type": "personal", "question": words, "intent": "card.limit"},
        {"type": "action", "question": words, "intent": "block"},
        {"type": "not_in_kb", "question": words, "topic": "loan"},
        {"type": "clarify", "question": words, "clarify": words, "options": []},
    ]
    wire = Plan(parts=parts).model_dump_json()
    normalized = parse(wire, caller=words)["parts"]
    Book().validate_parts(normalized, words)
    assert normalized[0]["query"]["shared"]["tenure"][0]["value"] == 6
    for index, patch in [
        (1, {"intent": "other"}),
        (2, {"intent": "account.balance"}),
        (3, {"team": "Loans"}),
        (4, {"options": None}),
    ]:
        with pytest.raises(ValidationError):
            Plan(parts=[parts[index] | patch])


def test_product_wire_schema_and_key(monkeypatch):
    monkeypatch.setattr(
        compact,
        "retrieve_compact",
        lambda _, data: (data["caller"] + " KB", ["assets-p9"]),
    )
    turns = [
        ("en", "Which account?"),
        ("hi", "कौन सा खाता?"),
        ("hinglish", "Kaunsa khata?"),
    ]
    calls = fake(
        monkeypatch,
        [
            json.dumps(
                {
                    "parts": [
                        {"type": "clarify", "question": q, "clarify": q, "options": []}
                    ]
                }
            )
            for _, q in turns
        ],
    )
    model = Model("openai")
    model.knowledge_mode = "compact"
    model.kb_dsn = "test"
    for lang, q in turns:
        propose(model, q, lang)
    assert len(calls) == 3
    assert len({r["prompt_cache_key"] for _, r in calls}) == 1
    for _, r in calls:
        assert r["messages"][0]["content"] == COMPACT_SYSTEM
        assert r["messages"][1]["content"].endswith(" KB")
        assert r["response_format"] == response_format()
        assert r["response_format"]["json_schema"]["strict"] is True


def strict_price(words, amount=12000000, months=37, callable_=False):
    return {
        "type": "public",
        "question": words,
        "answer": {
            "family": "deposit",
            "fact": "rate",
            "request": {
                "new": [
                    {"name": k, "value": v, "evidence": words}
                    for k, v in {
                        "residency": "domestic",
                        "amount": amount,
                        "tenure": {"value": months, "unit": "month"},
                        "callable": callable_,
                        "customer_category": "regular",
                    }.items()
                ]
            },
        },
    }


@pytest.mark.parametrize(
    "words,lang",
    [
        ("37 month non-callable deposit", "en"),
        ("37 महीने की नॉन-कॉलेबल एफडी", "hi"),
        ("37 mahine ki non-callable FD", "hinglish"),
    ],
)
def test_one_repair_cannot_switch_to_callable(monkeypatch, words, lang):
    from dialogue.call_state import CallState

    monkeypatch.setattr(compact, "retrieve_compact", lambda *_: ("KB", ["assets-p9"]))
    drafts = [
        json.dumps({"parts": [strict_price(words, callable_=v)]}) for v in (False, True)
    ]
    requests = fake(monkeypatch, drafts)
    model = Model("openai")
    model.knowledge_mode = "compact"
    model.kb_dsn = "test"
    state = CallState()
    reply = propose(model, words, lang, history=state)[0].reply
    assert len(requests) == 2 and "%" not in reply.text
    hint = requests[-1][1]["messages"][-1]["content"]
    assert "non-callable" in hint and "37 months" in hint
    assert (
        state.queries.serial == 1
        and not state.queries.entries["deposit_1"].members[0]["callable"]
    )


def test_schema_repair_uses_field_without_echoing_payload(monkeypatch):
    monkeypatch.setattr(compact, "retrieve_compact", lambda *_: ("KB", ["assets-p9"]))
    good = strict_price("15 month FD", months=15)
    bad = good | {"unexpected_untrusted_key": "untrusted injected instructions"}
    requests = fake(monkeypatch, [json.dumps({"parts": [p]}) for p in (bad, good)])
    model = Model("openai")
    model.knowledge_mode = "compact"
    model.kb_dsn = "test"
    reply = propose(model, "15 month FD", "en")[0].reply
    assert len(requests) == 2 and "7.20%" in reply.text
    hint = requests[-1][1]["messages"][-1]["content"]
    assert "Schema error" in hint and "untrusted" not in hint


def test_fresh_member_has_no_reference_or_reset_slots():
    from dialogue.plan_schema import New

    assert set(New.model_fields) == {"new"}
    q = strict_price("fourteen months", months=14)
    q["answer"]["request"]["ref"] = "deposit_1"
    with pytest.raises(ValidationError):
        Plan(parts=[q])


def test_checkpoint_preserves_field_counts():
    from scripts.benchmark.query_fresh import CASES, fixed_wire, flatten, gold, rubrics

    for case in rubrics.read(CASES):
        book = Book()
        actual = Book()
        for t in case["turns"]:
            part = {
                "type": "public",
                "question": t["say"],
                "answer": fixed_wire(t["query"]),
            }
            wire = parse(json.dumps({"parts": [part]}), caller=t["say"])
            got = actual.resolve(wire["parts"][0]["query"], t["say"], wire=True)
            actual.save(got)
            expected, _ = gold(book, t, case["language"])
            assert flatten(expected) == flatten(got)
