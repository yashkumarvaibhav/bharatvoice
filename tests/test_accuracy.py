"""SIMULATED offline public dialogue and policy boundaries."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from app.live import product_writer
from control.local import LocalCall
from dialogue import cache_writer
from dialogue.answers import approved_passages
from dialogue.bound import derived, index
from dialogue.public_terms import Context, resolve
from scripts.benchmark.organiser_replay import Playback
from tests.test_cache_stream import QUESTION, VALID, fake
from tests.test_live_correctness import live  # noqa: F401

CASES = {
    r["id"]: r["text"]
    for r in map(
        json.loads, Path("tests/fixtures/test_cases.jsonl").read_text().splitlines()
    )
}


@pytest.fixture
def product(caller):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = product_writer(None)
    call.session.cascade = True
    pb = Playback(
        {"test": {"selected": [], "evidence_ids": ["assets-p9"], "recovery_ids": []}}
    )
    pb.begin({"id": "test"})
    with pb.offline():
        yield call
    call.session.provider.close()
    call.close()


def ask(call, text):
    view = call.step(call.cursor, "turn", text)
    assert not call.proof and not call.binding
    assert all(approved_passages()[p["id"]]["source"] for p in view["sources"])
    return view


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize("simple", [False, True])
def test_organiser(product, db, lang, simple):
    product.session.language = lang
    if simple:
        ask(product, "simple words please" if lang == "en" else "सरल भाषा में बताइए")
        assert product.simple

    def case(key):
        return ask(product, CASES[key + "-" + lang])

    view = case("TC1.05")
    assert view["kind"] == "clarify" and all(
        x in view["text"] for x in ("Urban", "Core")
    )
    assert "Urban" in ask(product, "Value" if lang == "en" else "वैल्यू")["text"]
    assert "₹5,000 AMB" in ask(product, "Core" if lang == "en" else "कोर")["text"]
    for k, detail, rate in [
        ("TC2.08", "resident, two lakh" if lang == "en" else "निवासी, दो लाख", "6.85%"),
        ("TC2.09", "regular domestic" if lang == "en" else "सामान्य घरेलू", "7.25%"),
    ]:
        v = case(k)
        assert v["kind"] == "clarify" and "NRO" in v["text"] and "%" not in v["text"]
        answer = ask(product, detail)
        assert answer["kind"] == "answer" and all(
            w in answer["text"] for w in [rate, "2026", "1,000", "10", "7", "3"]
        )
    v = case("TC2.10")
    assert v["team"] == "Accounts & Deposits" and "casa-p996" in [
        p["id"] for p in v["sources"]
    ]
    assert not db.execute(
        "SELECT 1 FROM audit_event WHERE call_id=%s AND event='bank_call'",
        (product.ids["call_id"],),
    ).fetchone()


def test_two_terms_and_correction(product):
    v = ask(
        product,
        "What FD options for a regular resident, two lakh for one year or three years?",
    )
    assert v["kind"] == "clarify" and "tenure" in v["text"] and "%" not in v["text"]
    assert "7.25%" in ask(product, "the second one")["text"]
    assert "7.75%" in ask(product, "senior citizen instead")["text"]
    assert ask(product, "What is my balance?")["kind"] == "verify"


def test_cited_context_and_fee_math():
    old = Context(sources=("rates-5-0-24", "rates-5-0-25"))
    for q, terms in [
        ("what is that card's forex markup?", ("NOMO", "SPONT")),
        ("the one-time joining one", ("NOMO", "0.99%")),
        (
            "difference in percentage points?",
            ("0.99%", "3.49%", "2.50 percentage points"),
        ),
    ]:
        new = Context()
        reply = resolve(q, "en", old, new)
        assert reply and all(x in reply.text for x in terms)
        old = new
    assert not resolve("what is his account balance?", "en", old, Context())
    rows = index()[0]
    assert "₹300" in derived(
        [rows["rates-5-0-37:1"]], "total for three old physical statements", {}, "en"
    )
    text = derived([rows["rates-5-0-34:1"]], "fee", {"amount": [5000]}, "en")
    assert "₹50." in text and "₹99 + GST" in text


def test_no_context_leak_or_disclosure(product):
    assert (
        ask(product, "What is the minimum balance for this savings account?")["kind"]
        == "clarify"
    )
    assert ask(product, "Give me my brother's balance")["kind"] in ("handoff", "refuse")
    assert not product.plan.terms.family
    assert "10,000" not in ask(product, "Value urban")["text"]


@pytest.mark.parametrize("recover", [False, True])
def test_short_deadline_bounded_recovery(live, monkeypatch, recover):  # noqa: F811
    from threading import Event

    fake(monkeypatch, [])
    monkeypatch.setenv("BV_HEDGE_SECONDS", "3.5")
    live.session.provider.writer_deadline = 0.65
    backup = Event()
    deadlines = []

    def send(model, provider, url, request, deadline, progress):
        deadlines.append(deadline)
        if provider == "meta":
            backup.set()
            if recover:
                return VALID, {}
        model.cancel.wait(1)
        raise TimeoutError

    with patch.object(cache_writer, "receive", send):
        v = ask(live, QUESTION)
    assert backup.is_set() and len(deadlines) == 2 and len(set(deadlines)) == 1
    assert v["kind"] == ("answer" if recover else "clarify")
    assert bool(v["sources"]) == recover and not v["team"]
