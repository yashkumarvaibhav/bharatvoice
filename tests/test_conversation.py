import pytest

from control.local import LocalCall, Stale
from dialogue.llm import Model


def test_verify_once_until_expiry(caller, db):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")

    def step(action, value=None):
        return call.step(call.cursor, action, value)

    try:
        first = step("turn", "My primary savings balance")
        assert first["kind"] == "verify" and "₹" not in first["text"]
        assert step("verify", caller.entry.code)["kind"] == "read"
        for q in (
            "What is my loan outstanding?",
            "My FD balance?",
            "My next EMI amount?",
        ):
            view = step("turn", q)
            assert view["kind"] == "read" and "₹" in view["text"]
        assert db.execute(
            "SELECT count(*) FROM audit_event WHERE event='verification_result' AND call_id=%s",
            (call.ids["call_id"],),
        ).fetchone() == (1,)
        db.execute(
            "UPDATE verified_call SET expires_at=now()-interval '1 second' WHERE call_id=%s",
            (call.ids["call_id"],),
        )
        expired = step("turn", "My primary savings balance")
        assert (
            expired["kind"] == "verify"
            and "expired" in expired["text"]
            and "₹" not in expired["text"]
        )
        assert step("verify", caller.entry.code)["kind"] == "read"
        assert step("turn", "Temporarily block my debit card")["kind"] == "confirm"
        old = call.cursor
        assert step("cancel")["kind"] == "cancelled"
        with pytest.raises(Stale):
            call.step(old, "confirm")
        assert not db.execute("SELECT 1 FROM card_write").fetchone()
    finally:
        call.close()


@pytest.mark.parametrize("tier", ["cache", "retrieval"])
def test_public_then_multiple_personal(caller, db, monkeypatch, tier):
    monkeypatch.setenv("KB_CACHE_TOKENS", "1" if tier == "retrieval" else "80000")
    calls = []

    def propose(*args):
        calls.append(args[3]["mode"])
        draft = {
            "parts": [
                {
                    "question": "what is my emi",
                    "type": "personal",
                    "personal_field": "emi_due",
                },
                {
                    "question": "what is the personal loan tenure",
                    "type": "public",
                    "status": "answered",
                    "team": "Loans",
                    "claims": [
                        {
                            "passage_id": "assets-p9",
                            "quote": "Repayment tenure ranging from 12 months to 60 months.",
                            "say": "Personal loan tenure ranges from 12 months to 60 months.",
                        }
                    ],
                },
                {
                    "question": "my fd balance",
                    "type": "personal",
                    "personal_field": "fd_summary",
                },
            ],
            "reply": "Wrong ₹999.",
        }

        if calls[-1] == "CACHE":
            return draft
        public = draft["parts"][1]
        if calls[-1] == "ANSWER":
            return {"parts": [public]}
        public.update(
            status="retrieve",
            products=["personal loan"],
            conditions="tenure",
            claims=[],
        )
        return draft

    monkeypatch.setattr(
        "dialogue.generation.retrieve",
        lambda *_: (
            "[assets-p9] Repayment tenure ranging from 12 months to 60 months.",
            ["assets-p9"],
        ),
    )
    monkeypatch.setattr("dialogue.generation.completion", propose)
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        first = call.step(
            call.cursor,
            "turn",
            "What is my EMI? What is the personal loan tenure? And my FD balance?",
        )
        assert (
            first["kind"] == "verify"
            and first["sources"]
            and "60 months" in first["text"]
        )
        assert [i["outcome"] for i in first["outcomes"]] == [
            "verify",
            "answer",
            "verify",
        ]
        final = call.step(call.cursor, "verify", caller.entry.code)
        assert calls == ["CACHE"]
        assert "999" not in first["text"]
        from dialogue.answers import DIGEST

        assert db.execute(
            "SELECT detail FROM audit_event WHERE call_id=%s AND event='kb_version'",
            (call.ids["call_id"],),
        ).fetchone() == (DIGEST,)
        assert final["text"].count("₹") == 2 and all(
            i["outcome"] == "answer" for i in final["outcomes"]
        )
        assert db.execute(
            "SELECT count(*) FROM audit_event WHERE call_id=%s AND event='question_outcome'",
            (call.ids["call_id"],),
        ).fetchone() == (6,)
    finally:
        call.close()


def test_multi_team_summary_and_receipt(caller, db, monkeypatch):
    from dialogue import generation

    monkeypatch.setattr(generation, "retrieve", lambda *_: ("", []))

    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    monkeypatch.setattr(
        generation,
        "completion",
        lambda *a: {
            "parts": [
                {"question": q, "type": "not_in_kb", "team": "General"}
                for q in ("locker replacement fee", "credit card courier fee")
            ]
        },
    )
    try:
        first = call.step(
            call.cursor,
            "turn",
            "What is the locker replacement fee? How much is the credit card courier fee?",
        )
        assert (
            first["kind"] == "clarify"
            and "Cards" in first["text"]
            and "Accounts & Deposits" in first["text"]
        )
        assert not db.execute(
            "SELECT 1 FROM transfer WHERE call_id=%s", (call.ids["call_id"],)
        ).fetchone()
        last = call.step(call.cursor, "turn", "Cards please")
        assert last["kind"] == "acknowledged" and last["team"] == "Cards"
        assert len(last["summary"]) == 2
        assert db.execute(
            "SELECT team,summary FROM transfer WHERE call_id=%s", (call.ids["call_id"],)
        ).fetchone() == ("Cards", last["summary"])
    finally:
        call.close()


def test_one_team_after_personal_result(caller, db):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    try:
        first = call.step(
            call.cursor,
            "turn",
            "What is my FD balance and what is my FD maturity payout?",
        )
        assert first["kind"] == "verify"
        last = call.step(call.cursor, "verify", caller.entry.code)
        assert last["kind"] == "handoff" and last["team"] == "Accounts & Deposits"
        assert last["text"].index("₹") < last["text"].index("Would you")
        assert len(last["summary"]) == 1
    finally:
        call.close()


@pytest.mark.parametrize(
    "choice,expected",
    [
        ("चेक वाली टीम", "Payments"),
        ("card controls", "Cards"),
        ("kisi se bhi", "General"),
    ],
)
def test_checked_plan_with_unresolved_and_personal(
    caller, db, monkeypatch, choice, expected
):
    monkeypatch.setenv("KB_CACHE_TOKENS", "1")
    calls = []

    def plan(*args):
        calls.append(args[3]["mode"])
        return {
            "parts": [
                {"question": "cheque costs", "type": "not_in_kb", "team": "General"},
                {"question": "my emi", "type": "personal", "personal_field": "emi_due"},
                {"question": "card controls", "type": "not_in_kb", "team": "General"},
                {
                    "question": "my fd balance",
                    "type": "personal",
                    "personal_field": "fd_summary",
                },
            ]
        }

    monkeypatch.setattr("dialogue.generation.retrieve", lambda *_: ("", []))
    monkeypatch.setattr("dialogue.generation.completion", plan)
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        first = call.step(
            call.cursor,
            "turn",
            "Cheque costs, my EMI, card controls and my FD balance?",
        )
        assert first["kind"] == "verify" and first["text"] and "₹" not in first["text"]
        second = call.step(call.cursor, "verify", caller.entry.code)
        assert second["kind"] == "clarify" and second["text"].count("₹") == 2
        assert second["text"].rfind("₹") < second["text"].index("Which team")
        last = call.step(call.cursor, "turn", choice)
        assert last["kind"] == "acknowledged" and last["team"] == expected
        assert last["text"] and len(last["summary"]) == 2
        assert calls == ["CACHE"]
    finally:
        call.close()


def test_followup_reads_verified_channels(caller, db, monkeypatch):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    monkeypatch.setattr(
        "dialogue.generation.completion",
        lambda *a: {
            "parts": [
                {
                    "type": "personal",
                    "question": a[3]["caller"],
                    "intent": "card.ecom" if not a[3]["history"] else "card.pos",
                }
            ]
        },
    )
    try:
        first = call.step(call.cursor, "turn", "Is online enabled on my debit card?")
        assert first["kind"] == "verify"
        verified = call.step(call.cursor, "verify", caller.entry.code)
        assert verified["kind"] == "read" and verified["text"]
        follow = call.step(call.cursor, "turn", "What about ATM and shops?")
        assert (
            follow["kind"] == "read"
            and "ATM" in follow["text"]
            and "POS" in follow["text"]
        )
        assert db.execute(
            "SELECT count(*) FROM audit_event WHERE event='verification_result' AND call_id=%s",
            (call.ids["call_id"],),
        ).fetchone() == (1,)
    finally:
        call.close()


def test_current_keypad_without_pending_step_does_not_verify_or_write(caller, db):
    call = LocalCall(caller.control, caller.entry.customer_id, "hi")
    try:
        for action in ("verify", "confirm", "cancel"):
            cursor = call.cursor
            reply = call.step(
                cursor, action, caller.entry.code if action == "verify" else None
            )
            assert (
                reply["kind"] == "clarify" and reply["text"] and not reply["outcomes"]
            )
            assert call.proof is None and call.binding is None
            with pytest.raises(Stale):
                call.step(cursor, action)
        assert not db.execute(
            "SELECT 1 FROM audit_event WHERE call_id=%s AND event in ('verification_result','bank_call')",
            (call.ids["call_id"],),
        ).fetchone()
        assert not db.execute("SELECT 1 FROM card_write").fetchone()
    finally:
        call.close()


def test_ordered_queue_survives_retry_and_lost_session_slot(caller, monkeypatch):
    from app.contracts import result

    def planner(*args):
        # Deliberately reversed proposal, including an incorrect team.
        return {
            "parts": [
                {
                    "question": "UPI cooling period",
                    "type": "not_in_kb",
                    "team": "Loans",
                },
                {"question": "my EMI", "type": "personal", "personal_field": "emi_due"},
                {
                    "question": "my FD balance",
                    "type": "personal",
                    "personal_field": "fd_summary",
                },
            ]
        }

    monkeypatch.setattr("dialogue.generation.completion", planner)
    monkeypatch.setattr("dialogue.generation.retrieve", lambda *_: ("", []))
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        first = call.step(
            call.cursor, "turn", "My FD balance, my EMI and UPI cooling period?"
        )
        assert first["kind"] == "verify" and len(call.plan.pending_reads) == 2
        with monkeypatch.context() as patch:
            patch.setattr(call.control, "keypad", lambda _: result("DENIED_UNVERIFIED"))
            failed = call.step(call.cursor, "verify", caller.entry.code)
            assert (
                failed["kind"] == "verify"
                and failed["text"]
                and "₹" not in failed["text"]
            )
        call.session.active = None
        final = call.step(call.cursor, "verify", caller.entry.code)
        assert final["kind"] == "acknowledged" and final["team"] == "Payments"
        assert (
            final["text"].index("fixed deposit balance")
            < final["text"].index("EMI")
            < final["text"].index("cooling period")
        )
        assert not call.plan.pending_reads
    finally:
        call.close()


@pytest.mark.parametrize(
    "q,expected",
    [
        ("standing instructions", "Payments"),
        ("मेरे खाते की केवाईसी", "Accounts & Deposits"),
        ("unrecognised credit card charge", "Disputes"),
        ("loan fraud", "Fraud"),
        ("no-dues certificate", "Loans"),
        ("debit card controls", "Cards"),
        ("mutual fund SIP", "Investments & Insurance"),
        ("unrelated", "General"),
    ],
)
def test_team_requires_product_support(q, expected):
    from dialogue.teams import destination

    assert destination(q, [], "Cards") == expected
    assert destination("how long", ["assets-p8"], "Cards") == "Loans"


def test_holding_followup_does_not_override_hypothetical(caller, monkeypatch):
    from dialogue.holdings import intent

    call = LocalCall(caller.control, caller.entry.customer_id, "hi")
    call.session.provider = Model("openai")
    call.session.cascade = True
    monkeypatch.setattr(
        "dialogue.generation.completion",
        lambda *a: {
            "parts": [
                {
                    "type": "personal",
                    "question": a[3]["caller"],
                    "intent": "fd.maturity_date" if not a[3]["history"] else "fd.rate",
                }
            ]
        },
    )
    try:
        assert (
            call.step(call.cursor, "turn", "मेरी एफडी कब पूरी होगी?")["kind"] == "verify"
        )
        assert call.step(call.cursor, "verify", caller.entry.code)["kind"] == "read"
        view = call.step(call.cursor, "turn", "उसका ब्याज कितना है?")
        assert view["kind"] == "read" and "%" in view["text"]
        assert intent("what rate would i get on it if i open a new fd?", "fd") is None
    finally:
        call.close()


def test_missing_personal_clause_precedes_transfer(caller, monkeypatch):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    monkeypatch.setattr("dialogue.generation.retrieve", lambda *_: ("", []))
    monkeypatch.setattr(
        "dialogue.generation.completion",
        lambda *_: {
            "parts": [
                {
                    "question": "insurance payout rules",
                    "type": "not_in_kb",
                    "team": "Cards",
                }
            ]
        },
    )
    try:
        first = call.step(
            call.cursor, "turn", "Insurance payout rules and my credit card limit?"
        )
        assert first["kind"] == "verify" and "₹" not in first["text"]
        final = call.step(call.cursor, "verify", caller.entry.code)
        assert final["kind"] == "acknowledged"
        assert final["text"].index("₹") < final["text"].index("Investments & Insurance")
        for action in ("confirm", "cancel", "verify"):
            guidance = call.step(call.cursor, action)
            assert (
                guidance["kind"] == "acknowledged"
                and guidance["text"]
                and "₹" not in guidance["text"]
            )
    finally:
        call.close()
