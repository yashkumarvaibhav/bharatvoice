import pytest

from control.local import LocalCall, Stale
from dialogue.readback import Readback


@pytest.mark.parametrize("confidence", [None, 0.3])
def test_number_confirmation_is_not_action_consent(caller, db, confidence):
    c = LocalCall(caller.control, caller.entry.customer_id, "hinglish")
    try:
        question = "Regular FD ka rate 18 mahine ke liye?"
        first = c.speech(c.cursor, question, confidence)
        assert first["kind"] == "clarify" and "18 mahine" in first["text"]
        assert c.speech(c.cursor, "haan")["kind"] == "answer"
        assert c.speech(c.cursor, question)["kind"] == "answer"
        assert c.speech(c.cursor, "temporarily block debit card")["kind"] == "verify"
        with pytest.raises(Stale):
            c.speech(c.cursor, "yes")
        assert c.step(c.cursor, "verify", caller.entry.code)["kind"] == "confirm"
        with pytest.raises(Stale):
            c.speech(c.cursor, "haan")
        assert not db.execute("SELECT 1 FROM card_write").fetchone()
    finally:
        c.close()


def test_high_confidence_and_secret_suppression():
    state = Readback()
    assert state.hear("FD for 18 months", "en", 0.97)[1] is None
    assert state.hear("FD for १८ महीने", "hi", None)[1].kind == "clarify"
    assert state.hear("never share an OTP", "en", None)[1] is None
    assert state.pending is None
