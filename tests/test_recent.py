"""13c. Synthetic ledger rows, local call path, no external speech or planner."""

from datetime import date

import pytest
from pydantic import ValidationError

from app.contracts import Entities
from dialogue.history import lookup
from dialogue.session import redact
from scripts.callers import mobile_for
from tests.test_banking import postings  # noqa: F401
from tests.test_caller import phone, turn, verify  # noqa: F401


@pytest.mark.parametrize(
    ("language", "words", "choice"),
    [
        ("en", "last 5 transactions", "the first one"),
        ("en", "Show me my last five transactions", "the first one"),
        ("en", "last 5 transaction", "first account"),
        ("en", "last five transaction", "first"),
        ("hi", "मेरे पिछले पाँच लेनदेन बताइए", "पहला खाता"),
        ("hi", "आखिरी पांच ट्रांजैक्शन दिखाओ", "पहला"),
        ("hi", "पिछले ५ लेन-देन", "पहला"),
        ("hinglish", "Mere pichhle paanch transactions batao", "pehla"),
        ("hinglish", "Aakhri 5 transaction dikhao", "pehla"),
        ("hinglish", "pichle paanch len den batao", "pehla"),
    ],
)
def test_verified_selection(phone, db, postings, language, words, choice, monkeypatch):  # noqa: F811
    from dialogue.llm import Model

    def unexpected(*args, **kwargs):
        pytest.fail("Local history reached a model")

    monkeypatch.setattr("dialogue.generation.propose", unexpected)
    monkeypatch.setattr(Model, "propose", unexpected)
    with phone(mobile_for(db, postings)) as call:
        call.session.language = language
        call.session.cascade = True
        call.session.provider = Model("openai")
        try:
            prompt = call.speech(call.cursor, words, confidence=1)
            assert prompt["kind"] == "verify" and "₹" not in prompt["text"]
            assert not db.execute(
                "SELECT 1 FROM audit_event WHERE event='bank_call' AND call_id=%s",
                (call.ids["call_id"],),
            ).fetchone()
            menu = verify(call, postings)
            assert menu["kind"] == "clarify" and "₹" not in menu["text"]
            assert menu["protected_speech"]
            view = call.speech(call.cursor, choice, confidence=1)
            assert view["kind"] == "read" and view["protected_speech"]
            assert call.session.active.entities == Entities(count=5, last4="0001")
            assert [s[:5] for s in view["text"].split("₹")[1:]] == [
                "5,002",
                "4,999",
                "5,000",
                "5,001",
                "5,001",
            ]
        finally:
            call.session.provider.close()


def test_filtered_followups(phone, db, postings):  # noqa: F811
    with phone(mobile_for(db, postings)) as call:
        assert turn(call, "My first savings account balance")["kind"] == "verify"
        assert verify(call, postings)["kind"] == "clarify"
        assert turn(call, "the first one")["kind"] == "read"
        view = turn(call, "Last 5 debit transactions above ₹5000 in the last 7 days")
        assert view["text"].count("₹5,001") == 2 and "Only 2" in view["text"]
        assert view["protected_speech"] and view["text"].count("₹") == 2
        view = turn(
            call, "last five transactions for my second account in November 2026"
        )
        assert "Only 1" in view["text"] and "₹6,001" in view["text"]
        view = turn(call, "last 5 transactions of ₹5")
        assert "matching transaction" in view["text"] and "₹" not in view["text"]
        view = turn(call, "last transaction for my first account")
        assert "₹5,002" in view["text"] and view["text"].count("₹") == 1
        assert not call.session.active.entities.count


def test_counts_and_dates():
    today = date(2026, 12, 1)

    def parse(q):
        return lookup(q, today, None, None).entities

    assert parse("last five upi transactions of ₹500 on 5 november 2026") == Entities(
        count=5,
        category="upi",
        amount=500,
        start=date(2026, 11, 5),
        end=date(2026, 11, 5),
    )
    assert (
        parse("transactions in the last 5 days")
        == parse("transactions in the last five days")
        == Entities(start=date(2026, 11, 27), end=today)
    )
    assert parse("last ₹5 transaction") == Entities(latest=True, amount=5)
    assert parse("latest transaction") == Entities(latest=True)


def test_count_boundary(verified, postings):  # noqa: F811
    for value in [0, 6, True, "5", 5.0]:
        with pytest.raises(ValidationError):
            Entities(count=value)
    for intent, extra in [
        ("balance", {}),
        ("transactions", {"latest": True}),
        ("transactions", {"amount": 5, "above": 5}),
    ]:
        assert verified.propose(intent, count=5, **extra).code == "DENIED_INPUT"
    assert verified.propose("transactions", count=5).code == "CHOOSE_ACCOUNT"
    assert verified.propose("transactions", last4="0003", count=5).code == "NOT_FOUND"
    day = date(2026, 11, 25)
    assert (
        verified.propose("transactions", slot=1, latest=True, start=day, end=day).code
        == "CLARIFY"
    )
    rows = verified.propose("transactions", slot=1, count=5, start=day).fields[
        "transactions"
    ]
    assert [r["amount"] for r in rows] == [5002, 4999, 5000, 5001, 5001]


@pytest.mark.parametrize("accounts", [1, 3])
def test_organiser_rows(phone, db, simulation, accounts, monkeypatch):  # noqa: F811
    from dialogue.personal_speech import day, number
    from tests.test_caller import entry_with_accounts

    monkeypatch.setenv("BV_AS_OF", "2026-12-31")
    entry = entry_with_accounts(db, simulation, accounts)
    rows = db.execute(
        """SELECT txn_date, source_row, description, txn_type, amount
           FROM bank_transaction JOIN savings USING(account_no) JOIN keypad_credential USING(cif)
           WHERE customer_id=%s AND slot=%s AND txn_date<='2026-12-31'""",
        (entry["customer_id"], accounts),
    ).fetchall()
    with phone(mobile_for(db, entry)) as call:
        assert turn(call, "last five transactions")["kind"] == "verify"
        view = verify(call, entry)
        if accounts == 3:
            assert view["kind"] == "clarify" and len(call.session.labels) == 3
            view = turn(call, "third account")
        assert view["kind"] == "read" and view["protected_speech"]
        assert view["text"].count("₹") == min(5, len(rows))
        text = view["text"]
        for posted, _, desc, side, amount in sorted(rows, reverse=True)[:5]:
            verb = "credited to" if side == "Credit" else "debited from"
            line = f"On {day(posted, 'en')}, ₹{number(amount)} was {verb} your account for {desc}."
            assert line in text
            text = text.split(line, 1)[1]


def test_same_day_filtered_limit(db, verified, postings):  # noqa: F811
    # One day has six matching transfers and a newer non-match. Only source
    # order is known within a day. Do not infer a time for a singular request.
    day = date(2026, 12, 1)
    with db.transaction(force_rollback=True):
        db.execute(
            """INSERT INTO bank_transaction
            SELECT -100+n, account_no, %s, 'UPI Transfer', 'Debit', 100+n
            FROM savings CROSS JOIN generate_series(1,6) n
            WHERE right(account_no,4)='0001'""",
            (day,),
        )
        e = lookup(redact("last five UPI transactions today"), day, 1, None).entities
        data = verified.propose("transactions", **e.model_dump(exclude_none=True))
        assert [row["amount"] for row in data.fields["transactions"]] == [
            106,
            105,
            104,
            103,
            102,
        ]
        assert (
            verified.propose("transactions", slot=1, latest=True, category="upi").code
            == "CLARIFY"
        )
