"""D-073 SIMULATED conversations through the real streaming parser and call adapter."""

import json

import pytest

from control.local import LocalCall, Stale
from dialogue.answers import approved_passages
from dialogue.cache_checks import conflicts, verify
from dialogue.cache_writer import public_only
from dialogue.generation import propose
from dialogue.grounding import Rejected
from dialogue.llm import Model
from tests.test_cache_stream import fake
from voice.early import current_claim


def claim(key, text, role="answer"):
    return {
        "passage_id": key,
        "quote": approved_passages()[key]["text"],
        "say": text,
        "role": role,
    }


def draft(question, *claims, **extra):
    return json.dumps(
        {
            "parts": [
                {
                    "question": question,
                    "type": "public",
                    "status": "answered",
                    "claims": claims,
                    **extra,
                }
            ]
        }
    )


@pytest.fixture
def call(caller):
    session = LocalCall(caller.control, caller.entry.customer_id, "en")
    session.session.provider = Model("openai")
    session.session.cascade = True
    try:
        yield session
    finally:
        session.close()


def lookup(q, *slots, follow_up=False):
    return draft(
        q,
        type="table_lookup",
        status="table_lookup",
        slots=list(slots),
        follow_up=follow_up,
    )


def test_followup_and_changed_age(call, monkeypatch):
    turns = [
        (
            "regular domestic callable fd rate for 12 months?",
            {
                "tenure": "12 months",
                "residency": "domestic",
                "callable": "callable",
                "customer_category": "regular",
            },
            "6.35%",
        ),
        ("add one more day", {}, "7.10%"),
        ("the depositor is 67", {"customer_category": "regular"}, "7.60%"),
        ("and for 16 months?", {"tenure": "16 months"}, "7.50%"),
        ("instead age 45", {"age": "45"}, "7.00%"),
        ("what about nre for that term?", {"residency": "nre"}, "7.00%"),
        (
            "aur domestic senior ke liye?",
            {"residency": "domestic", "customer_category": "senior"},
            "7.50%",
        ),
    ]
    requests = fake(
        monkeypatch,
        [
            lookup(
                q,
                {
                    "family": "deposit",
                    "product": "fd",
                    "attribute": "rate",
                    "conditions": changes,
                },
                follow_up=bool(i),
            )
            for i, (q, changes, _) in enumerate(turns)
        ],
    )
    for i, (q, _, value) in enumerate(turns):
        result = call.step(call.cursor, "turn", q)
        assert result["kind"] == "answer" and value in result["text"], (
            i,
            result["text"],
        )
        assert len(requests) == i + 1
        assert len(requests[-1][1]["messages"]) == 2 * i + 2


def test_never_stream_or_transfer_context_without_value(call, monkeypatch):
    q = "the depositor is 69, what is the fd rate for 14 months?"
    context = claim("rates-2-0-2", "The slab is Less than 3 Crore.", "context")
    wrong = claim("rates-2-0-10", "The rate is 7.10%.")
    right = lookup(
        q,
        {
            "family": "deposit",
            "product": "fd",
            "attribute": "rate",
            "conditions": {"tenure": "14 months", "residency": "domestic"},
        },
    )
    fake(monkeypatch, [draft(q, context, wrong), right])
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    try:
        view = call.step(call.cursor, "turn", q)
        assert not heard and not view["sources"] and view["kind"] == "clarify"
        assert "can't confirm" in view["text"] and "Accounts" in view["text"]
        assert "slab" not in view["text"] and "Effective" not in view["text"]
        view = call.step(call.cursor, "turn", q)
        assert "7.60%" in view["text"] and "7.10%" not in view["text"]
    finally:
        current_claim.reset(token)


def test_terminal_current_cursor_has_explicit_reply(call, monkeypatch):
    q = "is delivery tracking available for cards?"
    requests = fake(monkeypatch, [draft(q, status="not_in_kb")])
    old = call.cursor
    view = call.step(old, "turn", q)
    assert view["kind"] == "acknowledged" and "ended" in view["text"]
    with pytest.raises(Stale):
        call.step(old, "turn", q)
    assert "ended" in call.step(call.cursor, "turn", q)["text"]
    assert "ended" in call.speech(call.cursor, q)["text"]
    assert len(requests) == 1


@pytest.mark.parametrize(
    "lang,q",
    [
        (
            "en",
            "compare altura and vetta annual fees",
        ),
        ("hi", "Altura और Vetta की सालाना फीस कितनी है?"),
        (
            "hinglish",
            "altura aur vetta ki fees kya hai?",
        ),
    ],
)
def test_two_products_and_missing_side(lang, q, monkeypatch):
    q = q.casefold()
    a = {
        "family": "credit",
        "product": "credit card",
        "variant": "Altura",
        "attribute": "annual fee",
    }
    b = a | {"variant": "Vetta"}
    fake(monkeypatch, [lookup(q, a, b), lookup(q, a, b | {"attribute": "unsupported"})])
    (good,) = propose(Model("openai"), q, lang)
    assert len(good.reply.citations) == 2 and not good.reply.queue
    assert (
        "2,999" in good.reply.text
        and "199" in good.reply.text
        and "2800" in good.reply.text
    )
    (partial,) = propose(Model("openai"), q, lang)
    assert partial.reply.queue and len(partial.reply.citations) == 1
    assert "Vetta" in partial.reply.text


def test_distinct_cases_keep_direction():
    p = approved_passages()["rates-7-0-5"]
    rows = []
    for quote in ("Up to 1 Lakh : ₹ 2/ transaction", "Above 1 Lakh: ₹ 10/ transaction"):
        verify("outward neft fee", p, quote, quote)
        with pytest.raises(Rejected):
            verify("inward neft fee", p, quote, quote)
        rows.append((p, quote, quote))
    assert not conflicts("outward neft fees", rows)
    p = approved_passages()["rates-7-0-9"]
    rows = [
        (p, p["text"], t) for t in ("First inward fee ₹500.", "Second inward fee ₹550.")
    ]
    assert not conflicts("first vs second inward return fee", rows)
    with pytest.raises(Rejected):
        verify("outward fee", p, p["text"], "₹550")


def test_option_labels_and_fragment(monkeypatch):
    q = "emi conversion fee?"
    other = "personal loan tenure?"
    fake(
        monkeypatch,
        [
            draft(q, status="clarify", options=["Xpress EMI", "Instant EMI"]),
            draft(
                other,
                claim("assets-p9", "Personal loan tenure is 12 months to 60 months."),
                claim("assets-p9", "or a group fixed deposit."),
            ),
        ],
    )
    assert (
        propose(Model("openai"), q, "hinglish")[0].reply.text
        == "Xpress EMI ya Instant EMI?"
    )
    reply = propose(Model("openai"), other, "en")[0].reply
    assert "60 months" in reply.text and "group" not in reply.text


@pytest.mark.parametrize(
    "q",
    [
        "required balance for kisan savings?",
        "minimum balance for my savings account?",
        "my daughter's eligibility for savings?",
        "mera card annual fee kya hai?",
        "मेरे खाते का न्यूनतम बैलेंस क्या है?",
    ],
)
def test_public_terms_stay_public(q):
    assert public_only(q) == q
    assert public_only("my actual balance?") == ""


def test_partial_hindi_offer_does_not_transfer(call, monkeypatch):
    q = "Altura और Vetta की सालाना फीस कितनी है?".casefold()
    a = {
        "family": "credit",
        "product": "credit card",
        "attribute": "annual fee",
        "variant": "Altura",
    }
    fake(
        monkeypatch,
        [
            lookup(q, a, a | {"variant": "Vetta", "attribute": "missing"}),
            lookup(q, a, a | {"variant": "Vetta"}),
        ],
    )
    first = call.step(call.cursor, "turn", q)
    assert first["kind"] == "answer" and "पुष्टि नहीं" in first["text"]
    second = call.step(call.cursor, "turn", q)
    assert second["kind"] == "answer" and "2,999" in second["text"]


def test_table_part_ignores_all_writer_prices(call, monkeypatch):
    q = "how much is the neft outward charge for ₹10 thousand?"
    item = {
        "product": "NEFT",
        "attribute": "fee",
        "amount": "10 thousand",
        "direction": "outward",
    }
    requests = fake(
        monkeypatch,
        [
            draft(
                q,
                claim("rates-7-0-5", "The fee is ₹999."),
                type="table_lookup",
                slots=[item],
            )
        ],
    )
    view = call.step(call.cursor, "turn", q)
    assert "₹ 2/" in view["text"] and "999" not in view["text"]
    assert "[rates-7-0-5]" not in requests[0][1]["messages"][0]["content"]
