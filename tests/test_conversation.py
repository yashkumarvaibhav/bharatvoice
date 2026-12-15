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


def test_public_then_multiple_personal(caller, db):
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
        assert final["text"].count("₹") == 2 and all(
            i["outcome"] == "answer" for i in final["outcomes"]
        )
        assert db.execute(
            "SELECT count(*) FROM audit_event WHERE call_id=%s AND event='question_outcome'",
            (call.ids["call_id"],),
        ).fetchone() == (6,)
    finally:
        call.close()
