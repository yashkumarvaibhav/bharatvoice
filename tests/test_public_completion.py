"""SIMULATED compact product path, including incorrect routing proposals."""

import pytest

from tests.test_binding import draft, raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401


def gap(q):
    return {"type": "not_in_kb", "team": "Cards", "question": q}


@pytest.mark.parametrize(
    "follow", ["Is Ixigo also free?", "क्या इक्सिगो भी फ्री है?", "Ixigo bhi free hai?"]
)
def test_named_fee_does_not_transfer(live, monkeypatch, follow):  # noqa: F811
    first = "What is the Vetta annual fee?"
    fake(monkeypatch, [raw(draft(first, "rates-5-0-4:1")), raw(gap(follow))])
    assert live.step(live.cursor, "turn", first)["kind"] == "answer"
    view = live.step(live.cursor, "turn", follow)
    assert view["kind"] == "answer" and not view["team"] and not live.proof
    assert "ixigo" in view["text"].lower() and {p["id"] for p in view["sources"]} == {
        "rates-5-0-13"
    }


@pytest.mark.parametrize(
    "follow",
    [
        "Two separate purchases, total before tax?",
        "दो अलग खरीद का कुल कितना?",
        "Do alag purchases ka total?",
    ],
)
def test_fee_arithmetic_stays_public(live, monkeypatch, follow):  # noqa: F811
    first = "Instant EMI conversion charge?"
    fake(
        monkeypatch,
        [
            raw(draft(first, "rates-5-0-34:2")),
            raw(
                {
                    "type": "personal",
                    "intent": "account.latest_transaction",
                    "question": follow,
                }
            ),
        ],
    )
    live.step(live.cursor, "turn", first)
    view = live.step(live.cursor, "turn", follow)
    assert view["kind"] == "answer" and "398" in view["text"] and not view["team"], (
        view["text"]
    )


@pytest.mark.parametrize("extra", ["not_in_kb", "personal"])
def test_duplicate_routing_proposal(live, monkeypatch, extra):  # noqa: F811
    q = "What is the Vetta annual fee?"
    fake(
        monkeypatch,
        [
            raw(
                draft(q, "rates-5-0-4:1"),
                gap(q) | {"type": extra, "intent": "card.outstanding"},
            )
        ],
    )
    view = live.step(live.cursor, "turn", q)
    assert (
        view["kind"] == "answer" and not view["team"] and not live.plan.pending_reads
    ), view["text"]
