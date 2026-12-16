"""07g SIMULATED whole-proposal and serial call regressions, offline even with keys."""

import json
from unittest.mock import patch

import pytest

from control.local import LocalCall
from dialogue.answers import approved_passages
from dialogue.bound import index, render
from dialogue.call_state import CallState
from dialogue.generation import propose
from dialogue.llm import Model
from scripts.benchmark import rubrics
from scripts.benchmark.binding_suite import claim, fixtures, measure
from scripts.benchmark.proposals import Tape
from tests.test_cache_stream import fake


def test_paired():
    result = measure(fixtures())
    assert result["original"] == 142 and result["added"] >= 5
    assert len(result["false_rejections"]) <= 2, result
    assert result["wrong"] >= 60 and not result["uncorrected"], result


def test_render_publication():
    from dialogue.probe import prefix

    for rid, r in index()[0].items():
        assert rid.split(":")[0] + " #" in prefix()
        assert all(k in approved_passages() for k in r["source_passages"])
        for lang in ("hi", "en", "hinglish"):
            assert render(r, lang)


def draft(q, *ids):
    return {"type": "public", "question": q, "claims": [{"row_id": rid} for rid in ids]}


def raw(*parts):
    return json.dumps({"parts": parts}, ensure_ascii=False)


@pytest.mark.parametrize(
    "turns",
    [
        [
            ("IMPS outward two thousand", "rates-7-0-6:3", "₹ 2.5"),
            ("Now two lakh", "rates-7-0-6:2", "₹ 15"),
            ("Reverse direction", "rates-7-0-6:4", "Nil"),
        ],
        [
            (
                "Domestic regular non-callable FD for 15 months on 1.5 crore",
                "rates-2-0-10:1",
                "7.20%",
            ),
            ("Make that callable", "rates-2-0-10:3", "7.10%"),
            ("Actually the depositor is 67", "rates-2-0-10:1", "7.60%"),
            ("Sorry, age 45", "rates-2-0-10:2", "7.10%"),
            ("Vetta annual fee", "rates-5-0-2:1", "₹2,999"),
        ],
        [
            ("Altura annual fee", "rates-5-0-3:1", "₹199"),
            ("And the Plus version?", "rates-5-0-2:1", "₹499"),
            ("the other one", "rates-5-0-3:1", "₹199"),
            ("both", "rates-5-0-2:1 rates-5-0-3:1", "₹300"),
        ],
    ],
)
def test_followups(turns, caller, monkeypatch):
    requests = fake(monkeypatch, [raw(draft(q, *ids.split())) for q, ids, _ in turns])
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        for q, _, wanted in turns:
            view = call.step(call.cursor, "turn", q)
            assert call.plan.state is call.session.public_history
            assert view["kind"] == "answer" and wanted in view["text"], view["text"]
            assert not call.accepted
        assert len(requests) == len(turns)
        if "Vetta" in turns[-1][0]:
            assert not {"amount", "tenure", "customer_category"}.intersection(
                call.plan.state.frame
            )
    finally:
        call.close()


def test_clarify_before_closure(caller, monkeypatch):
    q = "What is the medium locker rent and is insurance included?"
    missing = {
        "type": "not_in_kb",
        "question": "is insurance included?",
        "team": "Investments & Insurance",
    }
    fake(
        monkeypatch,
        [
            raw(draft("medium locker rent", "rates-4-1-6:2"), missing),
            raw(draft("category B", "rates-4-1-7:2")),
        ],
    )
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        a = call.step(call.cursor, "turn", q)
        assert (
            a["kind"] == "clarify"
            and a["text"].count("?") == 1
            and "category A" in a["text"]
            and "category B" in a["text"]
        )
        assert not a["team"] and not call.accepted
        b = call.step(call.cursor, "turn", "category B")
        assert (
            b["kind"] == "acknowledged"
            and b["team"] == "Investments & Insurance"
            and "₹2400" in b["text"]
        )
    finally:
        call.close()


def test_record_and_replay(caller, db, monkeypatch):
    q = "NEFT outward two lakh"
    row = {
        "id": "demo",
        "language": "en",
        "type": "public_multipart",
        "turns": [
            {"say": q},
            {"say": "reverse direction"},
            {"say": "make that outward again"},
        ],
    }
    texts = [
        raw(draft(q, "rates-7-0-5:2")),
        raw(draft("reverse direction", "bad:1")),
        raw(draft("outward", "rates-7-0-5:3")),
    ]
    fake(monkeypatch, texts)
    model = Model("openai")
    model.tape = Tape()
    original = rubrics.conversation(row, db, caller.entry.model_dump(), model)
    assert [t["proposals"] for t in original["turns"]] == [[s] for s in texts]
    replay = Model("openai")
    replay.tape = Tape.load([json.loads(json.dumps(original))])
    with (
        patch("dialogue.generation.completion", replay.tape.completion),
        patch("dialogue.cache_writer.receive", side_effect=AssertionError("offline")),
    ):
        again = rubrics.conversation(row, db, caller.entry.model_dump(), replay)
    assert [t["kind"] for t in again["turns"]] == ["answer", "clarify", "answer"]
    assert [t["reply"] for t in again["turns"]] == [
        t["reply"] for t in original["turns"]
    ]
    assert again["turns"][1]["outcomes"][0]["state"] == "failed"
    assert "₹ 10" in again["turns"][-1]["reply"]


def test_failure_with_gap_and_private_read(caller, monkeypatch):
    q = "Altura fee and my EMI and an insurance deadline?"
    bad = {
        "type": "public",
        "question": "altura fee",
        "claims": [claim("rates-5-0-2", "₹799") | {"quote": "invented"}],
    }
    read = {"type": "personal", "intent": "loan.emi_amount", "question": "my emi"}
    gap = {
        "type": "not_in_kb",
        "question": "insurance deadline",
        "team": "Investments & Insurance",
    }
    fake(monkeypatch, [raw(bad, read, gap), raw(draft("altura fee", "rates-5-0-2:1"))])
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        first = call.step(call.cursor, "turn", q)
        assert first["kind"] == "verify" and "waiting_verification" in {
            e["state"] for e in first["outcomes"]
        }
        next_view = call.step(call.cursor, "verify", caller.entry.code)
        assert (
            "₹" in next_view["text"]
            and next_view["kind"] == "clarify"
            and not call.accepted
        )
        final = call.step(call.cursor, "turn", "Altura fee")
        assert final["kind"] == "acknowledged" and "₹199" in final["text"]
    finally:
        call.close()


def test_invalid_responses_do_not_end_call(monkeypatch):
    fake(monkeypatch, ["{", "{}", raw(draft("annual fee", "rates-5-0-2:1"))])
    model = Model("openai")
    state = CallState()
    first = propose(model, "Altura fee", "en", history=state)[0].reply
    assert "Sorry" in first.text and not first.queue and model.samples[-1]["blocked"]
    assert "₹199" in propose(model, "annual fee", "en", history=state)[0].reply.text


def test_metrics():
    row = {
        "id": "bad",
        "supported": True,
        "passages": ["rates-5-0-28"],
        "proposal_correct": True,
    }
    t = {
        "kind": "acknowledged",
        "sources": row["passages"],
        "reply": "AU CA charges 2.99% per year.",
        "diagnostics": [
            {
                "blocked": True,
                "bindings": [
                    {
                        "row": "rates-5-0-28:2",
                        "text": "AU CA charges 2.99% per year.",
                        "language": "en",
                    }
                ],
            }
        ],
    }
    checks = rubrics.assertions(row, {"turns": [t]}, {})
    assert {"R1c", "R2c", "R7", "R8"} <= {x["rubric"] for x in checks if not x["pass"]}


def test_changed_amount_and_tenure():
    state = CallState()
    state.apply("One year and six months regular FD for one lakh")
    assert state.frame["tenure"] == [545]
    state.apply("Sorry, not one lakh, I meant two lakh")
    state.apply("No, not regular, senior")
    assert state.frame["amount"] == [200000] and state.frame["customer_category"] == [
        "senior"
    ]
    state.apply("what about NEFT outward?")
    assert not {"tenure", "customer_category", "amount"}.intersection(state.frame)


def test_explicit_bad_binding_metadata(monkeypatch):
    q = "How much is the Altura annual membership fee?"
    p = draft(q, "rates-5-0-2:1")
    p["claims"][0]["product"] = "fd"
    fake(monkeypatch, [raw(p)])
    item = propose(Model("openai"), q, "en")[0]
    assert (
        item.reply.kind == "clarify"
        and not item.reply.queue
        and "199" not in item.reply.text
    )


def test_ambiguity_even_if_model_guessed(monkeypatch):
    q = "IMPS outward fee?"
    fake(monkeypatch, [raw(draft(q, "rates-7-0-6:2"))])
    item = propose(Model("openai"), q, "en")[0]
    assert (
        item.reply.kind == "clarify"
        and "10,000" in item.reply.text
        and item.reply.text.count("?") == 1
    )


def test_explicit_human_after_answer(caller, monkeypatch):
    q = "Vetta annual fee and connect me to Cards"
    fake(monkeypatch, [raw(draft("Vetta annual fee", "rates-5-0-4:1"))])
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        view = call.step(call.cursor, "turn", q)
        assert (
            view["kind"] == "acknowledged"
            and view["team"] == "Cards"
            and "₹2,999" in view["text"]
        )
    finally:
        call.close()
