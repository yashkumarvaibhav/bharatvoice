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


@pytest.mark.parametrize(
    "q,pid,expected",
    [
        (
            "Inward savings cheque return charges, first and thereafter?",
            "rates-7-0-9",
            ["500", "550"],
        ),
        (
            "Outward cheque return charges for savings and current?",
            "rates-7-0-9",
            ["200", "100"],
        ),
        (
            "RuPay Classic vs Platinum debit card annual fees?",
            "rates-6-0-10",
            ["349", "499", "150"],
        ),
        (
            "Compare tax on interest for NRE and NRO accounts?",
            "casa-t24-4",
            ["Tax Free", "Taxable"],
        ),
    ],
)
def test_schedule_from_passage(live, monkeypatch, q, pid, expected):  # noqa: F811
    from dialogue.answers import approved_passages

    quote = approved_passages()[pid]["text"]
    fake(
        monkeypatch,
        [
            raw(
                {
                    "type": "public",
                    "question": q,
                    "claims": [{"passage_id": pid, "say": "terms", "quote": quote}],
                }
            )
        ],
    )
    view = live.step(live.cursor, "turn", q)
    assert view["kind"] == "answer" and all(x in view["text"] for x in expected), view[
        "text"
    ]
    assert view["sources"] and not view["team"]


def test_compare_previous_channels(live, monkeypatch):  # noqa: F811
    first = "NEFT charge to send ₹15,000?"
    follow = "Is IMPS cheaper?"

    def plan(q, fields):
        return raw(
            {
                "type": "public",
                "question": q,
                "query": {
                    "family": "transfer",
                    "fact": "fee",
                    "operation": "new",
                    "shared": fields,
                },
            }
        )

    fake(
        monkeypatch,
        [
            plan(
                first,
                {
                    "channel": ["neft", "NEFT"],
                    "direction": ["outward", "send"],
                    "amount": [15000, "₹15,000"],
                },
            ),
            plan(follow, {"channel": ["imps", "IMPS"]}),
        ],
    )
    live.step(live.cursor, "turn", first)
    view = live.step(live.cursor, "turn", follow)
    assert view["kind"] == "answer" and all(
        x in view["text"] for x in ("NEFT", "IMPS", "₹3", "option 1")
    ), view["text"]


def test_compare_prior_card_pair(live, monkeypatch):  # noqa: F811
    first = "Compare annual fees on Vetta and Zenith credit cards"
    follow = "Which of the two is cheaper on forex?"
    again = "How many percentage points less?"
    fake(
        monkeypatch,
        [
            raw(draft(first, "rates-5-0-4:1", "rates-5-0-5:1")),
            raw(gap(follow)),
            raw(gap(again)),
        ],
    )
    live.step(live.cursor, "turn", first)
    for q in (follow, again):
        view = live.step(live.cursor, "turn", q)
        assert view["kind"] == "answer" and all(
            x in view["text"]
            for x in ("Vetta", "Zenith", "2.99%", "1.99%", "1 percentage point")
        ), view["text"]
