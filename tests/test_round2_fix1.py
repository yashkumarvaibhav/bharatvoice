"""SIMULATED scope regressions. Use a live controller with an offline planner."""

import pytest

from tests.test_binding import draft, raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401


@pytest.mark.parametrize(
    "q",
    [
        "What annual fees are listed for RuPay Classic and Platinum debit cards?",
        "रुपे क्लासिक और प्लेटिनम डेबिट कार्ड की सालाना फीस बताइए।",
        "RuPay Platinum aur Classic debit card ki yearly fees batao",
        "List the Classic and Platinum RuPay debit card fees",
        "क्लासिक और प्लेटिनम रुपे डेबिट कार्ड की फीस क्या है?",
        "RuPay Classic debit card aur Platinum debit card ki fees?",
    ],
)
def test_network_tiers(live, monkeypatch, q):  # noqa: F811
    fake(monkeypatch, [raw(draft(q, "rates-6-0-6:1"))])
    view = live.step(live.cursor, "turn", q)
    text = view["text"]
    assert view["kind"] == "answer" and "349" in text and "499" in text, text
    assert "Business" not in text and "Classic" in text and "Platinum" in text
    assert {p["id"] for p in view["sources"]} == {"rates-6-0-9", "rates-6-0-10"}


@pytest.mark.parametrize(
    "context,question,label",
    [
        (
            "I have a Royale Salary account",
            "Is there an annual fee for the Royale debit card?",
            "Salary",
        ),
        ("मेरे पास रॉयल सैलरी खाता है", "रॉयल डेबिट कार्ड का शुल्क लगेगा क्या?", "Salary"),
        (
            "Mera Royale NRE khata hai",
            "Royale debit card par fees lagti hai kya?",
            "NRE",
        ),
    ],
)
@pytest.mark.parametrize("join", [", ", " — "])
def test_qualified_waiver(live, monkeypatch, context, question, label, join):  # noqa: F811
    fake(monkeypatch, [raw(draft(question, "rates-6-0-5:1"))])
    view = live.step(live.cursor, "turn", context + join + question)
    text = view["text"]
    assert view["kind"] == "answer" and label in text, text
    assert any(zero in text for zero in ("zero", "शून्य")), text
    assert not any(
        word in text for word in ("1399", "499", "Current", "Chartered", "Secretary")
    ), text
    assert {p["id"] for p in view["sources"]} == {"rates-6-0-5"}


@pytest.mark.parametrize(
    "public,excluded",
    [
        (
            "What is the personal loan foreclosure fee after 16 months",
            "please don't check my account",
        ),
        ("पर्सनल लोन में 15 महीने बाद फोरक्लोजर शुल्क क्या है", "मेरे खाते की जाँच मत करें"),
        (
            "Personal loan ka foreclosure charge 20 months ke baad kya hai",
            "mera khata check mat karna",
        ),
    ],
)
@pytest.mark.parametrize("kind", ["personal", "not_in_kb", "clarify"])
def test_no_lookup_is_not_a_request(live, monkeypatch, public, excluded, kind):  # noqa: F811
    extra = {"type": kind, "question": excluded}
    if kind == "personal":
        extra["intent"] = "account.balance"
    elif kind == "not_in_kb":
        extra["team"] = "General"
    fake(monkeypatch, [raw(draft(public, "assets-p58:1"), extra)])
    view = live.step(live.cursor, "turn", public + ", " + excluded)
    assert view["kind"] == "answer" and "?" not in view["text"], view["text"]
    assert "3%" in view["text"] and not live.plan.pending_reads
    assert all(o["state"] == "answered" for o in view["outcomes"])


@pytest.mark.parametrize(
    "lang,q,expected",
    [
        (
            "en",
            "Royale Salary and NRE debit card annual fees?",
            ["rates-6-0-5:6", "rates-6-0-5:5"],
        ),
        (
            "hi",
            "रुपे डेबिट कार्ड के क्लासिक और प्लेटिनम की फीस क्या है?",
            ["rates-6-0-10:1", "rates-6-0-9:1"],
        ),
        (
            "hinglish",
            "RuPay ke Platinum aur Classic debit card ki fees?",
            ["rates-6-0-9:1", "rates-6-0-10:1"],
        ),
    ],
)
def test_exact_tiers_split_proposal(monkeypatch, lang, q, expected):
    from dialogue import bound, options
    from dialogue.call_state import CallState
    from tests.test_round2 import run

    rows = [bound.index()[0][rid] for rid in expected]
    pids = {r["source_passages"][0] for r in rows}
    result, _ = run(
        monkeypatch,
        CallState(),
        q,
        lang,
        [draft(r["variant"], r["id"]) for r in rows],
        pids,
    )
    assert len(result) == 1
    assert result[0].reply.text == options.sentence(rows, lang)
    assert {p["id"] for p in result[0].reply.citations} == pids


def test_positive_read_survives_exclusion(live, monkeypatch):  # noqa: F811
    public = "personal loan foreclosure fee after 17 months"
    fake(
        monkeypatch,
        [
            raw(
                draft(public, "assets-p58:1"),
                {"type": "personal", "question": "my EMI", "intent": "loan.emi_amount"},
            )
        ],
    )
    view = live.step(
        live.cursor, "turn", public + ", don't check my balance, tell me my EMI"
    )
    assert view["kind"] == "verify" and "3%" in view["text"]
    assert len(live.plan.pending_reads) == 1
    assert live.plan.pending_reads[0][0].field == "emi_due"
