"""SIMULATED product regressions."""

import pytest

from dialogue.cache_writer import public_only
from dialogue.session import redact


@pytest.mark.parametrize(
    "words",
    [
        "FCNR deposit in US dollars, rate on 499,999 dollars for eighteen months?",
        "USD499999",
        "$499,999",
        "rs. 123456",
        "deposit 100000",
        "transfer 123456",
        "123456 days",
        "balance 120000",
        "fee 120000",
        "50000 months",
        "जमा राशि ४९९९९९ डॉलर",
        "पचास हज़ार या 50000 रुपये",
        "499999 dollar ka rate?",
        "amount 250000 rupaye",
        "50000 saal",
        "123456 years",
    ],
)
def test_public_quantity(words):
    assert public_only(words, planning=True) == words.casefold()


@pytest.mark.parametrize(
    "words",
    [
        "OTP 123456 dollars",
        "verification code 123456 USD",
        "pin 123456 rupees",
        "CVV 123456 days",
        "password 123456",
        "passcode 123456",
        "सुरक्षा कोड 123456 रुपये",
        "सत्यापन कोड 123456 डॉलर",
        "ओटीपी १२३४५६",
        "mera code 123456 rupaye",
        "123456",
        "एक दो तीन चार पाँच छह",
        "balance 12-34-56-78",
        "ending 123456 dollars",
        "USD 499999 and 123456",
        "fee for 123456",
    ],
)
def test_secret_still_vetoes_whole_turn(words):
    assert not redact(words)


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
@pytest.mark.parametrize(
    "questions,rid,prices",
    [
        (
            [
                "Value Salary debit card annual fee?",
                "वैल्यू सैलरी डेबिट कार्ड का सालाना शुल्क?",
                "Value Salary debit card ki annual fee?",
            ],
            "rates-6-0-8:3",
            ["349"],
        ),
        (
            [
                "Outward cheque return fee?",
                "जावक चेक वापसी शुल्क?",
                "Outward cheque return ka charge?",
            ],
            "rates-7-0-9:1",
            ["200", "100"],
        ),
        (
            [
                "Inward cheque return fee for savings?",
                "बचत खाते में आवक चेक वापसी का शुल्क?",
                "Savings inward cheque return ki fee?",
            ],
            "rates-7-0-9:2",
            ["500", "550"],
        ),
        (
            [
                "Women savings minimum balance?",
                "Women बचत खाते में न्यूनतम बैलेंस?",
                "Women savings ka minimum balance?",
            ],
            "rates-1-1-11:1",
            ["10,000", "5,000"],
        ),
    ],
)
def test_public_options(monkeypatch, lang, questions, rid, prices):
    from dialogue.generation import propose
    from dialogue.llm import Model
    from kb import compact
    from tests.test_binding import draft, raw
    from tests.test_cache_stream import fake

    monkeypatch.setattr(compact, "retrieve_compact", lambda *_: ("KB", ["assets-p9"]))
    q = questions[["en", "hi", "hinglish"].index(lang)]
    fake(monkeypatch, [raw(draft(q, rid))])
    model = Model("openai")
    model.knowledge_mode = "compact"
    model.kb_dsn = "test"
    reply = propose(model, q, lang)[0].reply
    assert reply.kind == "answer" and reply.citations and "?" not in reply.text
    assert len(model.samples[-1]["bindings"]) == 2, reply.text
    assert all(price in reply.text for price in prices)


@pytest.mark.parametrize("lang", ["en", "hi", "hinglish"])
def test_short_transfer_options(lang):
    from dialogue.queries import Book
    from dialogue.query_executor import run
    from scripts.benchmark.query_edges import query

    for fields, n in [
        ({"channel": "rtgs"}, 2),
        ({"amount": 200000, "direction": "outward"}, 3),
        ({"channel": "imps"}, 0),
    ]:
        raw = query("transfer", "fee", **fields)
        result = run(Book(), raw, "fixture", lang, wire=True)
        assert len(result.rows) == n and bool(result.field) == (not n)


@pytest.mark.parametrize(
    "lang,human,q",
    [
        ("en", "I want a human agent for my loan", "What is the personal loan tenure?"),
        ("hi", "लोन विभाग से बात करनी है", "पर्सनल लोन की अवधि क्या है?"),
        ("hinglish", "Loan team se baat karni hai", "Personal loan ka tenure kya hai?"),
    ],
)
def test_public_after_queue(caller, db, lang, human, q):
    from unittest.mock import patch

    from control.local import LocalCall, Stale
    from dialogue.llm import Model
    from tests.test_cache_stream import CLAIM

    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        first = call.step(call.cursor, "turn", human)
        assert first["kind"] == "acknowledged"
        with patch(
            "dialogue.generation.completion",
            return_value={
                "parts": [{"type": "public", "question": q, "claims": [CLAIM]}]
            },
        ):
            view = call.step(call.cursor, "turn", q)
        assert (
            view["kind"] == "answer"
            and first["team"] in view["text"]
            and view["sources"]
        ), view
        second = call.step(call.cursor, "turn", "Connect me to Cards")
        assert second["kind"] == "acknowledged" and second["ref"] != first["ref"]
        assert db.execute(
            "SELECT count(distinct receipt) FROM transfer t JOIN audit_event e ON e.event_id=t.offer_id WHERE e.call_id=%s",
            (call.ids["call_id"],),
        ).fetchone() == (2,)
        call.session.cascade = False
        assert (
            call.step(call.cursor, "turn", "My primary savings balance")["kind"]
            == "verify"
        )
    finally:
        call.close()
    with pytest.raises(Stale):
        call.step(call.cursor, "turn", q)


def test_pending_receipt_survives_public_question(caller):
    from unittest.mock import patch

    from control.local import LocalCall
    from dialogue.llm import Model
    from tests.test_cache_stream import CLAIM, QUESTION

    call = LocalCall(
        caller.control, caller.entry.customer_id, "en", queue_offline_once=True
    )
    call.session.cascade = True
    call.session.provider = Model("openai")
    try:
        first = call.step(call.cursor, "turn", "I want a human agent for my loan")
        assert first["kind"] == "receipt_pending"
        with patch(
            "dialogue.generation.completion",
            return_value={
                "parts": [{"type": "public", "question": QUESTION, "claims": [CLAIM]}]
            },
        ):
            view = call.step(call.cursor, "turn", QUESTION)
        assert view["sources"] and "request is with" not in view["text"]
        delivery = call.step(call.cursor, "retry")
        assert delivery["ref"] == first["ref"] and delivery["kind"] == "acknowledged"
    finally:
        call.close()


@pytest.mark.parametrize(
    "lang,prospective,past",
    [
        (
            "en",
            "If I swipe my Vetta credit card in foreign currency, what percentage do I pay?",
            "What did I pay last month?",
        ),
        (
            "hi",
            "अगर मैं Vetta क्रेडिट कार्ड से विदेशी मुद्रा में भुगतान करूँ तो कितना शुल्क लगेगा?",
            "पिछले महीने मैंने कितना भुगतान किया?",
        ),
        (
            "hinglish",
            "Agar main Vetta credit card se foreign currency swipe karun toh kitna charge?",
            "Maine pichhle mahine kitna pay kiya tha?",
        ),
        (
            "hinglish",
            "Agar main ATM se paise nikalun toh kitna charge?",
            "ATM ka charge pichhle mahine kya tha?",
        ),
    ],
)
def test_published_charge_over_personal_proposal(monkeypatch, lang, prospective, past):
    from dialogue.generation import propose
    from dialogue.llm import Model
    from dialogue.rewrite import private_query
    from dialogue.routing import prospective_charge, public_scope
    from kb import compact
    from tests.test_binding import raw
    from tests.test_cache_stream import fake

    monkeypatch.setattr(compact, "retrieve_compact", lambda *_: ("KB", ["assets-p9"]))
    fake(
        monkeypatch,
        [
            raw(
                {
                    "type": "personal",
                    "intent": "account.last_debit",
                    "question": prospective,
                }
            )
        ],
    )
    model = Model("openai")
    model.knowledge_mode = "compact"
    model.kb_dsn = "test"
    reply = propose(model, prospective, lang)[0].reply
    assert reply and reply.kind == "answer" and reply.citations, reply
    assert ("2.5%" if "ATM" in prospective else "2.99%") in reply.text
    assert not public_scope(past.casefold())
    assert private_query(past.casefold()) and not prospective_charge(past.casefold())


def test_unspecified_forex_gives_cited_range(monkeypatch):
    from dialogue.generation import propose
    from dialogue.llm import Model
    from kb import compact
    from tests.test_binding import raw
    from tests.test_cache_stream import fake

    q = "If I swipe in foreign currency, what percentage do I pay?"
    monkeypatch.setattr(compact, "retrieve_compact", lambda *_: ("KB", ["assets-p9"]))
    fake(
        monkeypatch,
        [raw({"type": "personal", "intent": "card.last_four", "question": q})],
    )
    model = Model("openai")
    model.knowledge_mode = "compact"
    model.kb_dsn = "test"
    reply = propose(model, q, "en")[0].reply
    assert reply.citations and "0%" in reply.text and "3.5%" in reply.text
    assert reply.text.count("?") == 1
