"""SIMULATED repair with no strict schema or unchecked speech."""

import json
from copy import deepcopy

import pytest

from app.live import product_writer
from dialogue.call_state import CallState
from dialogue.generation import propose
from dialogue.queries import Book
from dialogue.repair import preserves
from kb import compact
from tests.test_cache_stream import fake


@pytest.mark.parametrize(
    "lang,words", [("en", "two lakh"), ("hi", "दो लाख"), ("hinglish", "do lakh")]
)
def test_amount_retry(monkeypatch, lang, words):
    text = "IMPS send " + words
    q = {
        "family": "transfer",
        "fact": "fee",
        "operation": "new",
        "shared": {
            "amount": "AMOUNT_2",
            "direction": ["outward", "send"],
            "channel": ["imps", "IMPS"],
        },
        "amount_roles": {"AMOUNT_1": "transaction"},
    }
    good = deepcopy(q)
    good["shared"]["amount"] = ["AMOUNT_1", words]
    model = product_writer("test")
    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([["assets-p9"]])
    )
    requests = fake(monkeypatch, [json.dumps({"query": x}) for x in (q, good)])
    state = CallState()
    try:
        (result,) = propose(model, text, lang, history=state)
    finally:
        model.close()
    assert len(requests) == 2 and state.queries.serial == 1
    assert (
        result.reply.citations
        and "AMOUNT_1" in requests[-1][1]["messages"][-1]["content"]
    )
    assert state.queries.entries["transfer_1"].members[0]["amount"] == 200000


def test_block_changed_repair():
    a = {
        "parts": [
            {
                "type": "public",
                "query": {
                    "family": "deposit",
                    "fact": "rate",
                    "shared": {
                        "callable": [False, "no withdrawal"],
                        "amount": "AMOUNT_1",
                    },
                },
            }
        ]
    }
    for key, value in (("callable", [True, "withdrawal"]), ("amount", "AMOUNT_2")):
        b = deepcopy(a)
        b["parts"][0]["query"]["shared"][key] = value
        assert not preserves(a, b)


def test_missing_retained_row_is_not_a_new_offer(monkeypatch):
    state = CallState()
    state.queries = Book()
    q = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {
            "tenure": [{"unit": "month", "value": 14}, "14 months"],
            "callable": [False, "non-callable"],
            "amount": [12000000, "120 lakh"],
        },
    }
    state.queries.save(state.queries.resolve(q, "non-callable 14 months 120 lakh"))
    words = "37 months"
    rev = {
        "family": "deposit",
        "fact": "rate",
        "operation": "revise",
        "ref": "deposit_1",
        "shared": {"tenure": [{"unit": "month", "value": 37}, words]},
    }
    changed = deepcopy(rev)
    changed["shared"]["callable"] = [True, words]
    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([["assets-p9"]])
    )
    model = product_writer("test")
    requests = fake(monkeypatch, [json.dumps({"query": x}) for x in (rev, changed)])
    try:
        (part,) = propose(model, words, "en", history=state)
    finally:
        model.close()
    assert len(requests) == 2 and "%" not in part.reply.text
    assert "non-callable" in requests[-1][1]["messages"][-1]["content"]
    assert (
        state.queries.serial == 2
        and not state.queries.entries["deposit_2"].members[0]["callable"]
    )
