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
        "operation": "new",
        "fact": "rate",
        "ref": "",
        "alternatives": [],
        "reset": [],
        "shared": [
            {
                "name": "tenure",
                "value": {"value": 6, "unit": "month"},
                "evidence": words,
            }
        ],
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
