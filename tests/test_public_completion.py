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


@pytest.mark.parametrize(
    "q,labels",
    [
        ("Two duplicate physical statements, total?", ["₹100", "₹200"]),
        ("दो डुप्लीकेट स्टेटमेंट का कुल शुल्क?", ["₹100", "₹200"]),
        ("Do duplicate statements ka total?", ["₹100", "₹200"]),
        (
            "What is the minimum balance for Women savings in urban and core?",
            ["10,000", "5,000", "urban", "core"],
        ),
        ("What is the penalty for missing AMB on Royale?", ["6%", "600", "3 months"]),
        ("Vikaas account shortfall penalty and cap?", ["6%", "50", "PMJJBY"]),
    ],
)
def test_complete_schedule(live, monkeypatch, q, labels):  # noqa: F811
    fake(monkeypatch, [raw(gap(q))])
    view = live.step(live.cursor, "turn", q)
    assert (
        view["kind"] == "answer"
        and view["sources"]
        and all(x in view["text"] for x in labels)
    ), view["text"]


@pytest.mark.parametrize(
    "months,change", [(15, "0.1 percentage points"), (14, "unchanged")]
)
def test_day_change(live, monkeypatch, months, change):  # noqa: F811
    q = f"Domestic FD of two lakh for {months} months?"
    follow = "Does adding a day change the rate?"
    plan = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {
            "tenure": [{"value": months, "unit": "month"}, f"{months} months"],
            "amount": [200000, "two lakh"],
        },
    }
    fake(
        monkeypatch,
        [raw({"type": "public", "question": q, "query": plan}), raw(gap(follow))],
    )
    live.step(live.cursor, "turn", q)
    view = live.step(live.cursor, "turn", follow)
    assert (
        view["kind"] == "answer"
        and change in view["text"]
        and "Option 2" in view["text"]
    ), view["text"]
    assert len(live.session.provider.samples[-1]["queries"][0]["rows"]) == 2


def test_single_turn_change_keeps_both_terms():
    from dialogue.queries import Book
    from dialogue.query_executor import run

    caller = "For 15 months does adding a day change the FD rate?"
    q = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {"tenure": [{"value": 15, "unit": "month"}, "15 months"]},
    }
    out = run(Book(), q, caller, "en", wire=True)
    assert len(out.rows) == 2 and all(
        x in out.reply.text for x in ("7.10%", "7.00%", "0.1 percentage points")
    )


@pytest.mark.parametrize(
    "q,proposal,label",
    [
        (
            "What is the annual fee for Value Salary debit card?",
            {"claims": [{"row_id": "rates-6-0-8:3"}]},
            "349",
        ),
        (
            "RTGS fee?",
            {
                "query": {
                    "family": "transfer",
                    "operation": "new",
                    "fact": "fee",
                    "shared": {"channel": ["rtgs", "RTGS"]},
                }
            },
            "10",
        ),
        (
            "If I swipe in foreign currency, what percentage do I pay?",
            {"type": "personal", "intent": "card.last_four"},
            "3.5%",
        ),
        (
            "Two duplicate statements, total?",
            {"type": "not_in_kb", "team": "Cards"},
            "200",
        ),
    ],
)
def test_schedule_r1c(live, monkeypatch, q, proposal, label):  # noqa: F811
    from scripts.benchmark.rubrics import additional

    fake(monkeypatch, [raw({"question": q, "type": "public"} | proposal)])
    view = live.step(live.cursor, "turn", q)
    diag = live.session.provider.samples[-1]
    assert diag.get("queries") or diag.get("calculations")
    assert label in view["text"]
    turn = {
        "kind": view["kind"],
        "reply": view["text"],
        "sources": [p["id"] for p in view["sources"]],
        "diagnostics": [diag],
        "question": q,
    }
    for change, ok in [
        ({}, True),
        ({"sources": []}, False),
        ({"reply": view["text"].replace(label, "wrong")}, False),
    ]:
        checks = []
        additional(
            {"turns": [{}]},
            [turn | change],
            lambda k, v, _, checks=checks: checks.append(v) if k == "R1c" else None,
        )
        assert checks and all(checks) == ok


@pytest.mark.parametrize(
    "q",
    [
        "How much is in my primary savings account?",
        "मेरे बचत खाते में कितना है?",
        "Mere savings account mein kitna hai?",
    ],
)
def test_balance_wording_before_residual_transfer(live, monkeypatch, q):  # noqa: F811
    fee = "Vetta annual fee?"
    fake(monkeypatch, [raw(gap(q), draft(fee, "rates-5-0-4:1"))])
    view = live.step(live.cursor, "turn", q + " " + fee)
    assert "2,999" in view["text"] and view["kind"] == "verify" and not view["team"], (
        view["text"]
    )


@pytest.mark.parametrize(
    "q,expected",
    [
        ("बचत खाते में आवक चेक वापसी का पहली बार और उसके बाद कितना शुल्क है?", ["500", "550"]),
        (
            "Do duplicate physical credit card statements ka total fee kitna hoga?",
            ["100", "200"],
        ),
    ],
)
def test_localized_schedule_gap(live, monkeypatch, q, expected):  # noqa: F811
    fake(monkeypatch, [raw(gap(q))])
    view = live.step(live.cursor, "turn", q)
    assert view["kind"] == "answer" and all(x in view["text"] for x in expected), view[
        "text"
    ]


def test_channel_comparison_recovers_from_unusable_refs():
    from dialogue.queries import Book
    from dialogue.query_executor import run
    from scripts.benchmark.query_edges import query

    book = Book()
    run(
        book,
        query("transfer", "fee", amount=15000, direction="outward", channel="neft"),
        "fixture",
        "en",
    )
    result = run(
        book,
        {
            "family": "transfer",
            "operation": "compare",
            "fact": "cheapest",
            "alternatives": ["previous", "imps"],
        },
        "Would IMPS be cheaper?",
        "en",
        wire=True,
    )
    assert all(k in result.reply.text for k in ["NEFT", "IMPS", "₹3", "option 1"])


def test_sibling_passages_and_citation_audit(live, monkeypatch):  # noqa: F811
    from dialogue.answers import approved_passages
    from scripts.benchmark.rubrics import additional

    q = "Compare tax on interest for NRE and NRO accounts."
    ids = ["casa-p814", "casa-p815"]
    claims = [
        {"passage_id": pid, "quote": approved_passages()[pid]["text"], "say": "Terms."}
        for pid in ids
    ]
    fake(monkeypatch, [raw({"type": "public", "question": q, "claims": claims})])
    view = live.step(live.cursor, "turn", q)
    assert view["text"].count(".") == 1 and all(
        k in view["text"] for k in ("tax-free", "taxable")
    )
    diag = live.session.provider.samples[-1]
    assert diag["queries"][0]["passages"] == ids
    for sources in (ids, ids[:1]):
        checks = []
        additional(
            {"turns": [{}]},
            [
                {
                    "kind": "answer",
                    "reply": view["text"],
                    "sources": sources,
                    "diagnostics": [diag],
                }
            ],
            lambda k, v, _, checks=checks: checks.append(v) if k == "R1c" else None,
        )
        assert checks and all(checks) == (sources == ids)
