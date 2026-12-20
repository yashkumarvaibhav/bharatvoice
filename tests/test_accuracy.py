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
    balance = ask(product, "Core" if lang == "en" else "कोर")["text"]
    assert "₹5,000" in balance and "AMB" in balance
    assert ("(AMB)" in balance) == simple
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


def test_regional_knowledge(product):
    from dialogue.accessibility import SIMPLE
    from scripts.benchmark.accuracy import read, regional

    cases = read(Path("bench/results-10a/public.jsonl"))
    assert len(cases) == 80
    with (
        patch("dialogue.indic.caller.translate", side_effect=AssertionError),
        patch("dialogue.indic.render.translate", side_effect=AssertionError),
    ):
        for row in cases:
            lang = row["language"]
            product.session.language = lang
            product.simple = False
            normal = regional(product, row)
            ask(product, SIMPLE[lang][0].split("|")[0])
            assert product.simple
            assert regional(product, row) == normal


def test_transfer_comparison_requires_shared_principal():
    from dialogue.queries import Book
    from dialogue.query_executor import run
    from scripts.benchmark.query_edges import query

    book = Book()
    for channel in ("rtgs", "neft"):
        run(
            book,
            query(
                "transfer", "fee", channel=channel, amount=250000, direction="outward"
            ),
            "fixture",
            "en",
        )
    raw = {
        "family": "transfer",
        "operation": "compare",
        "fact": "fee",
        "alternatives": [{"ref": "bad"}, {"ref": "worse"}],
    }
    q = "Include IMPS and compare all three outward fees"
    result = run(book, raw, q, "en", wire=True)
    assert len(result.rows) == 3
    assert all(k in result.reply.text for k in ("RTGS", "NEFT", "IMPS", "₹ 15"))
    from dialogue.options import transfer_trio

    assert not transfer_trio(q + " for ₹500", book)
    assert not transfer_trio(q, Book())


def test_condition_and_source_checks():
    from dialogue.bound import mentions_subject

    assert not mentions_subject(
        "किस्त की तारीख बदलवाने का शुल्क", [approved_passages()["assets-p48"]]
    )
    for question, expected in [
        ("What is the minimum balance for this account?", ("Urban", "Core")),
        (
            "Do I lose interest when I place a 3-in-1 trade order?",
            ("available balance", "temporarily"),
        ),
        (
            "Which parent can manage the kids account?",
            ("parent or legal guardian", "limits"),
        ),
        (
            "Charges for outward cheque returns for both savings and current accounts?",
            ("₹200", "₹100"),
        ),
    ]:
        reply = resolve(question, "en", Context(), Context())
        assert reply and all(term in reply.text for term in expected)
    with patch("dialogue.public_terms.approved", return_value=False):
        assert not resolve(
            "Standard RTGS sender or recipient fees?", "en", Context(), Context()
        )


def test_markup_selection_does_not_cross_products():
    old = Context("markup", {"cards": ["nomo", "spont"]})
    assert not resolve(
        "What is the difference between two loan interest rates?", "en", old, Context()
    )
    assert not resolve("Can you block that other card?", "en", old, Context())
    assert not resolve("Tell me his credit limit", "en", old, Context())


def test_recovery_and_timer_have_one_slot():
    from time import monotonic
    from types import SimpleNamespace
    from unittest.mock import Mock

    from dialogue.hedge import Race
    from dialogue.recovery import replan_public

    deadline = monotonic() + 8
    race = Race(deadline, None)
    assert race.claim("hedge")
    complete = Mock(side_effect=AssertionError)
    data = {"deadline": deadline, "caller": "fd tenure? and savings minimum?"}
    parts = [
        {"type": "not_in_kb", "question": q} for q in ("fd tenure", "savings minimum")
    ]
    result = replan_public(
        SimpleNamespace(race=race), parts, data, {}, complete, "", {}
    )
    assert all(p.get("status") == "clarify" for p in result)
    complete.assert_not_called()


def test_explicit_joining_and_renewal_sum(product):
    v = ask(product, "Total for one NOMO joining fee and one SPONT annual fee")
    assert v["kind"] == "answer" and all(
        term in v["text"] for term in ("NOMO", "199", "SPONT", "299", "498")
    )
    assert {p["id"] for p in v["sources"]} == {"rates-5-0-24", "rates-5-0-25"}
    for ambiguous in (
        "NOMO joining and SPONT annual total for two years",
        "NOMO annual and SPONT joining fees combined, one each",
    ):
        assert not resolve(ambiguous, "en", Context(), Context())


def test_exact_card_age_conflict():
    reply = resolve(
        "Can a 10 year old child get the kids debit card?", "en", Context(), Context()
    )
    assert reply.queue == "Cards" and "10+" in reply.text and "above 10" in reply.text
    assert {"casa-p409", "casa-t14-3"} <= {p["id"] for p in reply.citations}
