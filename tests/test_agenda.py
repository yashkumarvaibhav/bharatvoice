"""Closed SIMULATED part accounting across merged speech and protected gates."""

from unittest.mock import patch

import pytest

from control.agenda import validate
from control.local import LocalCall
from dialogue.llm import Model
from tests.test_binding import draft


def exercise(caller, question, parts):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.cascade = True
    call.session.provider = Model("openai")
    with patch("dialogue.generation.completion", return_value={"parts": parts}):
        view = call.step(call.cursor, "turn", question)
    return call, view


def test_dropped_span_and_suppressed_clarification(caller):
    question = "How much is the Vetta annual fee? What is the home loan rate?"
    call, view = exercise(
        caller, question, [draft("Vetta annual fee", "rates-5-0-4:1")]
    )
    assert [e["state"] for e in view["outcomes"]] == ["answered", "failed"]
    assert view["outcomes"][1]["reason"] == "unplanned_part"
    call.close()
    call, view = exercise(
        caller,
        question,
        [
            {"question": q, "type": "public", "status": "clarify"}
            for q in question.split("?")[:-1]
        ],
    )
    assert [e["state"] for e in view["outcomes"]] == ["clarify", "clarify"]
    assert view["text"].count("?") == 1
    call.close()


def test_shared_sentence_and_partial_failure(caller):
    q = "Platinum debit card annual fee and waiver?"
    call, view = exercise(
        caller, q, [draft(q, "rates-6-0-6:1"), draft(q, "rates-6-0-6:2")]
    )
    assert len(view["outcomes"]) == 2 and all(
        e["state"] == "answered" for e in view["outcomes"]
    )
    assert view["text"].count("499") == 1
    call.close()
    call, view = exercise(caller, q, [draft(q, "rates-6-0-6:1", "unknown:1")])
    (event,) = view["outcomes"]
    assert event["state"] == "failed" and event["reason"]
    call.close()


def test_pending_is_not_a_receipt(caller):
    call = LocalCall(
        caller.control, caller.entry.customer_id, "en", queue_offline_once=True
    )
    call.session.cascade = True
    call.session.provider = Model("openai")
    view = call.step(call.cursor, "turn", "I want a human agent")
    assert (
        view["kind"] == "receipt_pending"
        and view["outcomes"][0]["reason"] == "receipt_pending"
    )
    receipt = call.step(call.cursor, "retry")
    assert receipt["outcomes"][0]["state"] == "transferred"
    parts = [
        draft("Vetta annual fee?", "rates-5-0-4:1"),
        draft("Altura annual fee?", "rates-5-0-2:1"),
    ]
    with patch("dialogue.generation.completion", return_value={"parts": parts}):
        after = call.step(call.cursor, "turn", "Vetta annual fee? Altura annual fee?")
    assert len(after["outcomes"]) == 2 and all(
        e["state"] == "answered" for e in after["outcomes"]
    )
    call.close()


@pytest.mark.parametrize(
    "events",
    [
        [],
        [{"number": 1, "state": "failed"}],
        [{"number": 1, "state": "pending"}],
        [{"number": 1, "state": "answered"}] * 2,
    ],
)
def test_reject_invalid_snapshots(events):
    with pytest.raises(ValueError):
        validate(events)
