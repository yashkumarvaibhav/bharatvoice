"""12-banking. Offline calls against the SIMULATED 12d bank and independent records."""

import json
import re
from pathlib import Path

import pytest

from control.local import Stale
from scripts.callers import mobile_for
from tests.test_caller import phone, records, turn, verify  # noqa: F401

CASES = {
    row["id"]: row["text"]
    for row in map(
        json.loads, Path("tests/fixtures/test_cases.jsonl").read_text().splitlines()
    )
}


def cancelled(view, lang):
    assert view["kind"] == "cancelled"
    assert ("cancelled" if lang == "en" else "रद्द") in view["text"]
    assert not view["label"]


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize("case", ["TC4.07", "MTC.02"])
def test_unselected_card(phone, db, simulation, lang, case):  # noqa: F811
    entry = simulation[1][0]
    with phone(mobile_for(db, entry)) as call:
        call.session.language = lang
        if case == "MTC.02":
            assert turn(call, CASES["MTC.01-" + lang])["kind"] == "clarify"
        pause = call.speech(call.cursor, CASES[case + "-" + lang])
        cancelled(pause, lang)
        assert "?" in pause["text"] and not re.search(r"\d", pause["text"])
        assert not call.proof and not call.binding
        credit = case == "TC4.07"
        kind = (
            ("Credit" if credit else "Debit")
            if lang == "en"
            else ("क्रेडिट" if credit else "डेबिट")
        )
        prompt = turn(call, kind)
        assert prompt["kind"] == "verify" and not re.search(r"\d", prompt["text"])
        assert not db.execute(
            "SELECT 1 FROM audit_event WHERE call_id=%s AND event='bank_call'",
            (call.ids["call_id"],),
        ).fetchone()
        answer = verify(call, entry)
        assert answer["protected_speech"]
        assert re.findall(r"\d+", answer["text"]) == ["0106" if credit else "3257"]
        assert (
            not call.binding
            and not db.execute("SELECT 1 FROM pending_action").fetchone()
        )
        assert not db.execute("SELECT 1 FROM card_write").fetchone()


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize(
    "case,mode", [("TC4.07", "temporarily"), ("MTC.02", "permanently")]
)
def test_cancel_binding(phone, db, simulation, records, lang, case, mode):  # noqa: F811
    entry = simulation[1][0]
    before = records.get("/records/1").json()
    with phone(mobile_for(db, entry)) as call:
        call.session.language = lang
        assert turn(call, f"{mode} block my debit card")["kind"] == "verify"
        assert verify(call, entry)["kind"] == "confirm"
        cursor, old = call.cursor, call.binding
        # The mic is paused at confirmation. A replacement turn may only
        # cancel, never act as the confirmation keypad event.
        pause = turn(call, CASES[case + "-" + lang])
        cancelled(pause, lang)
        assert pause["protected_speech"]
        assert re.findall(r"\d+", pause["text"]) == [old.last4]
        assert not call.binding and not call.session.pending
        assert not db.execute("SELECT 1 FROM pending_action").fetchone()
        assert db.execute(
            "SELECT event FROM audit_event WHERE request_id=%s ORDER BY event_id",
            (old.request_id,),
        ).fetchall() == [("confirmation_issued",), ("confirmation_invalidated",)]
        with pytest.raises(Stale):
            call.step(cursor, "confirm")
        assert call.step(call.cursor, "confirm")["kind"] == "clarify"
        assert call.control.confirm(old, call.proof).code == "DENIED_CONFIRMATION"
        assert not db.execute(
            "SELECT 1 FROM audit_event WHERE call_id=%s AND (event='confirmation_used' OR (event='bank_call' AND detail=%s))",
            (call.ids["call_id"], old.action),
        ).fetchone()
    after = records.get("/records/1").json()
    assert before["cards"] == after["cards"]
    assert not after["changes"] and not after["legacy"]
    assert not db.execute("SELECT 1 FROM card_write").fetchone()
    assert not db.execute(
        "SELECT * FROM card_controls EXCEPT SELECT * FROM initial"
    ).fetchone()


def test_cancel_before_keypad(phone, db, simulation):  # noqa: F811
    entry = simulation[1][0]
    with phone(mobile_for(db, entry)) as call:
        assert turn(call, "Temporarily block my debit card")["kind"] == "verify"
        view = turn(call, CASES["MTC.02-en"])
        assert view["kind"] == "verify" and "cancelled" in view["text"]
        assert not re.search(r"\d", view["text"])
        answer = verify(call, entry)
        cancelled(answer, "en")
        assert re.findall(r"\d+", answer["text"]) == ["3257"]
        assert not call.binding
        assert not db.execute("SELECT 1 FROM card_write").fetchone()


def test_scoped_card_projection(verified):
    assert verified.propose("card_labels").code == "DENIED_INPUT"
    assert verified.propose("card_labels", card_kind="credit").fields == {
        "last4": "0106"
    }
    assert (
        verified.propose("card_labels", card_kind="debit", last4="0106").code
        == "NOT_FOUND"
    )
    assert (
        verified.propose("card_labels", card_kind="credit", last4="3257").code
        == "NOT_FOUND"
    )


def test_pause_credit_context(phone, db, simulation):  # noqa: F811
    entry = simulation[1][0]
    with phone(mobile_for(db, entry)) as call:
        assert turn(call, "When is my credit card payment due?")["kind"] == "verify"
        assert verify(call, entry)["kind"] == "read"
        pause = turn(call, CASES["TC4.07-en"])
        cancelled(pause, "en")
        assert pause["protected_speech"] and re.findall(r"\d+", pause["text"]) == [
            "0106"
        ]
        assert not call.binding


def test_cancellation_timeout_never_claims_success(caller, monkeypatch):
    from control.local import LocalCall

    call = LocalCall(caller.control, caller.entry.customer_id, "en")

    def offline(request):
        assert request.intent == "cancel"
        raise TimeoutError

    monkeypatch.setattr(call.session, "submit", offline)
    pause = turn(call, CASES["MTC.02-en"])
    assert pause["team"] == "Cards" and "cancelled" not in pause["text"]
    assert not re.search(r"\d", pause["text"])
    call.close()


def assert_history(view, lang, rows):
    from dialogue.personal_speech import day, number

    assert view["protected_speech"] and view["kind"] == "read"
    assert view["team"] == "Accounts & Deposits"
    text = view["text"]
    assert "Accounts & Deposits" in text and "?" in text
    assert ("limited" if lang == "en" else "सीमित") in text
    assert ("complete statement" if lang == "en" else "पूरे स्टेटमेंट") in text
    if not rows:
        assert ("no matching" if lang == "en" else "नहीं मिला") in text
    assert text.count("₹") == len(rows)
    for label, date, desc, direction, amount in rows:
        when = day(date, lang)
        value = "₹" + number(amount)
        if lang == "en":
            verb = "credited to" if direction == "Credit" else "debited from"
            line = f"On {when}, {value} was {verb} account ending {label} for {desc}."
        else:
            post, verb = ("में", "जमा हुए") if direction == "Credit" else ("से", "कटे")
            line = f"{when} को {label} वाले खाते {post} {desc} के लिए {value} {verb}।"
        assert line in text
        text = text.split(line, 1)[1]


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize("as_of", ["2026-12-31", "2026-12-19", "2026-07-15"])
def test_organiser_history(phone, db, simulation, monkeypatch, lang, as_of):  # noqa: F811
    from datetime import date, timedelta

    from dialogue.llm import Model

    def unexpected(*args, **kwargs):
        pytest.fail("Local history lookup reached a model")

    monkeypatch.setattr("dialogue.generation.propose", unexpected)
    monkeypatch.setattr(Model, "propose", unexpected)
    monkeypatch.setenv("BV_AS_OF", as_of)
    today = date.fromisoformat(as_of)
    start = today - timedelta(days=6)
    entry = simulation[1][0]
    # Independent query includes excluded rows as well. Filter in Python.
    stored = db.execute(
        """SELECT right(account_no,4),txn_date,description,txn_type,amount
        FROM savings JOIN bank_transaction USING(account_no) JOIN keypad_credential USING(cif)
        WHERE customer_id=%s ORDER BY txn_date DESC,source_row DESC""",
        (entry["customer_id"],),
    ).fetchall()
    expected = [r for r in stored if start <= r[1] <= today and r[4] > 5000]
    with phone(mobile_for(db, entry)) as call:
        call.session.language = lang
        call.session.cascade = True
        call.session.provider = Model("openai")
        try:
            prompt = call.speech(call.cursor, CASES["TC6.04-" + lang], confidence=1)
            assert prompt["kind"] == "verify" and not prompt["protected_speech"]
            assert not re.search(r"₹|\d", prompt["text"])
            assert not db.execute(
                "SELECT 1 FROM audit_event WHERE event='bank_call' AND call_id=%s",
                (call.ids["call_id"],),
            ).fetchone()
            view = verify(call, entry)
            e = call.session.active.entities
            assert (e.start, e.end, e.above, e.amount, e.direction) == (
                start,
                today,
                5000,
                None,
                None,
            )
            assert_history(view, lang, expected)
            assert not db.execute(
                "SELECT 1 FROM transfer WHERE call_id=%s", (call.ids["call_id"],)
            ).fetchone()
            assert call.step(call.cursor, "accept")["kind"] == "acknowledged"
            assert db.execute(
                "SELECT team,verified FROM transfer WHERE call_id=%s",
                (call.ids["call_id"],),
            ).fetchone() == ("Accounts & Deposits", True)
        finally:
            call.session.provider.close()


@pytest.fixture
def postings(db, simulation, monkeypatch):
    monkeypatch.setenv("BV_AS_OF", "2026-12-01")
    rows = [
        ("0001", "2026-11-24", "Debit", 7001),
        ("0001", "2026-11-25", "Debit", 5001),
        ("0001", "2026-11-25", "Debit", 5001),
        ("0001", "2026-11-26", "Credit", 5000),
        ("0001", "2026-11-30", "Debit", 4999),
        ("0001", "2026-12-01", "Credit", 5002),
        ("0001", "2026-12-02", "Credit", 7002),
        ("0002", "2026-11-27", "Credit", 6001),
        ("0003", "2026-11-27", "Credit", 8001),
    ]
    try:
        for i, (label, posted, direction, amount) in enumerate(rows, 1):
            db.execute(
                """INSERT INTO bank_transaction
                SELECT %s,account_no,%s::date,'Test Posting',%s,%s FROM savings
                WHERE right(account_no,4)=%s""",
                (-i, posted, direction, amount, label),
            )
        yield simulation[1][0]
    finally:
        db.execute(
            "DELETE FROM bank_transaction WHERE source_row BETWEEN %s AND -1",
            (-len(rows),),
        )


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_threshold_scope(phone, db, postings, lang):  # noqa: F811
    entry = postings
    first = [
        ("0001", "2026-12-01", "Test Posting", "Credit", 5002),
        *[("0001", "2026-11-25", "Test Posting", "Debit", 5001)] * 2,
    ]
    second = [("0002", "2026-11-27", "Test Posting", "Credit", 6001)]
    with phone(mobile_for(db, entry)) as call:
        call.session.language = lang
        text = CASES["TC6.04-" + lang].rstrip(".।")
        assert turn(call, text)["kind"] == "verify"
        assert_history(verify(call, entry), lang, first[:1] + second + first[1:])
        scoped = text + (" for my first account" if lang == "en" else " मेरे पहले खाते में")
        assert_history(turn(call, scoped), lang, first)
        assert_history(turn(call, text), lang, first)
        new = text + (
            " for account ending 0002" if lang == "en" else " खाते के अंतिम चार अंक 0002"
        )
        assert_history(turn(call, new), lang, second)
        assert_history(turn(call, text), lang, second)
        assert_history(
            turn(call, text + (" for all accounts" if lang == "en" else " सभी खातों में")),
            lang,
            first[:1] + second + first[1:],
        )
        foreign = new.replace("0002", "0003")
        denied = turn(call, foreign)
        assert "₹" not in denied["text"] and "0003" not in denied["text"]
        assert not db.execute("SELECT 1 FROM card_write").fetchone()


def test_singular_account_choice(phone, db, postings):  # noqa: F811
    with phone(mobile_for(db, postings)) as call:
        assert (
            turn(
                call, "Show transactions above ₹5000 in my account for the last 7 days"
            )["kind"]
            == "verify"
        )
        menu = verify(call, postings)
        assert menu["kind"] == "clarify" and menu["protected_speech"]
        assert call.session.labels == ("0001", "0002") and "₹" not in menu["text"]
        assert_history(
            turn(call, "0002"),
            "en",
            [("0002", "2026-11-27", "Test Posting", "Credit", 6001)],
        )


@pytest.mark.parametrize(
    "text",
    [
        "Credit transactions above ₹5,000 from account ending 0001 last seven days",
        "Show credit transactions above ₹5,000 for my first account",
    ],
)
def test_direction(phone, db, postings, text):  # noqa: F811
    with phone(mobile_for(db, postings)) as call:
        assert turn(call, text)["kind"] == "verify"
        view = verify(call, postings)
        assert view["team"] == "Accounts & Deposits"
        assert "₹5,002" in view["text"] and "debited" not in view["text"]
        assert "0002" not in view["text"] and "₹5,000" not in view["text"]


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_third_account(phone, db, simulation, lang):  # noqa: F811
    from tests.test_caller import entry_with_accounts

    entry = entry_with_accounts(db, simulation, 3)
    expected = db.execute(
        """SELECT right(account_no,4),txn_date,description,txn_type,amount
        FROM savings JOIN bank_transaction USING(account_no) JOIN keypad_credential USING(cif)
        WHERE customer_id=%s AND slot=3 ORDER BY txn_date DESC,source_row DESC""",
        (entry["customer_id"],),
    ).fetchall()
    assert expected
    with phone(mobile_for(db, entry)) as call:
        call.session.language = lang
        text = (
            "List transactions above ₹0 in my third account"
            if lang == "en"
            else "मेरे तीसरे खाते में ₹0 से अधिक के सभी लेनदेन बताइए"
        )
        assert turn(call, text)["kind"] == "verify"
        assert_history(verify(call, entry), lang, expected)


@pytest.mark.parametrize(
    "filter_text",
    [
        "at least ₹5000",
        "above ₹5000 or equal",
        "above ₹5,00",
        "above ₹4,000 or ₹5000",
        "above ₹5.50",
        "above -5000",
        "above",
        "₹5000 या अधिक",
    ],
)
def test_ambiguous_filters(filter_text):
    from app.calendar import as_of
    from dialogue.history import lookup

    assert (
        lookup(
            f"transactions {filter_text} in the last seven days", as_of(), None, None
        ).intent
        == "history_details"
    )


def test_balance_slot_to_history_then_new_ending(phone, db, postings):  # noqa: F811
    with phone(mobile_for(db, postings)) as call:
        assert turn(call, "My second savings account balance")["kind"] == "verify"
        assert "0002" in verify(call, postings)["text"]
        assert_history(
            turn(call, CASES["TC6.04-en"]),
            "en",
            [("0002", "2026-11-27", "Test Posting", "Credit", 6001)],
        )
        assert call.session.active.entities.slot == 2
        assert_history(
            turn(
                call,
                "Credit transactions above ₹5000 from account ending 0001 last seven days",
            ),
            "en",
            [("0001", "2026-12-01", "Test Posting", "Credit", 5002)],
        )
        assert call.session.active.entities.slot is None
        db.execute(
            "UPDATE verified_call SET expires_at=now() WHERE call_id=%s",
            (call.ids["call_id"],),
        )
        expired = turn(call, CASES["TC6.04-en"])
        assert expired["kind"] == "verify" and not re.search(r"₹|\d", expired["text"])
        assert not call.session.active.entities.last4 and not call.plan.slot
