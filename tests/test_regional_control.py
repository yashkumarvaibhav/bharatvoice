import pytest

from app.languages import REGIONAL
from app.live import product_writer
from control.local import LocalCall, Stale
from dialogue.indic.phrases import SELECT
from scripts.benchmark.indic_cases import BALANCE, BLOCK
from scripts.benchmark.indic_journeys import JOURNEYS, journey


@pytest.mark.parametrize("k", REGIONAL)
def test_product_controls(db, simulation, k, monkeypatch):
    monkeypatch.setenv("CI", "1")
    model = product_writer("")
    try:
        for name in JOURNEYS:
            evidence = journey(db, simulation[1][0], model, k, name)
            assert evidence["pass"], (k, name, evidence)
    finally:
        model.close()


@pytest.mark.parametrize("k", REGIONAL)
def test_stale_confirmation(caller, db, k):
    c = LocalCall(caller.control, caller.entry.customer_id, k)
    try:
        assert c.step(c.cursor, "turn", BLOCK[k])["kind"] == "verify"
        assert c.step(c.cursor, "verify", caller.entry.code)["kind"] == "confirm"
        old = c.cursor
        assert c.step(old, "cancel")["kind"] == "cancelled"
        with pytest.raises(Stale):
            c.step(old, "confirm")
        assert c.step(c.cursor, "confirm")["kind"] != "applied"
        assert not db.execute("SELECT 1 FROM card_write").fetchone()
    finally:
        c.close()


@pytest.mark.parametrize("k", REGIONAL)
def test_first_words_and_legacy_switch(caller, k):
    c = LocalCall(caller.control, caller.entry.customer_id, "en")
    try:
        c.session.detected = k
        assert c.speech(c.cursor, BALANCE[k])["language"] == k
        view = c.step(c.cursor, "verify", caller.entry.code)
        assert SELECT[k] in view["text"] and view["protected_speech"]
        read = c.step(c.cursor, "turn", "First one, please switch to English")
        assert read["language"] == "en" and "0001" in read["text"]
    finally:
        c.close()


@pytest.mark.parametrize("k", REGIONAL)
@pytest.mark.parametrize("event", ["spoken", "replay", "expiry", "failure"])
def test_only_one_verified_write(caller, db, k, event, monkeypatch):
    from app.contracts import result
    from dialogue.indic.phrases import APPLIED
    from dialogue.indic_numbers import YES

    c = LocalCall(caller.control, caller.entry.customer_id, k)
    try:
        assert c.step(c.cursor, "turn", BLOCK[k])["kind"] == "verify"
        assert c.step(c.cursor, "verify", caller.entry.code)["kind"] == "confirm"
        before = c.cursor
        if event == "spoken":
            with pytest.raises(Stale):
                c.speech(c.cursor, YES[k])
            assert c.step(c.cursor, "cancel")["kind"] == "cancelled"
        elif event == "replay":
            assert c.step(c.cursor, "confirm")["kind"] == "applied"
            with pytest.raises(Stale):
                c.step(before, "confirm")
            assert c.step(c.cursor, "confirm")["kind"] != "applied"
        else:
            if event == "expiry":
                db.execute(
                    "UPDATE pending_action SET expires_at=clock_timestamp()-interval '1 minute' WHERE call_id=%s",
                    (c.ids["call_id"],),
                )
            else:
                monkeypatch.setattr(c.control, "confirm", lambda *_: result("FAILED"))
            assert APPLIED[k] not in c.step(c.cursor, "confirm")["text"]
        assert db.execute("SELECT count(*) FROM card_write").fetchone()[0] == int(
            event == "replay"
        )
    finally:
        c.close()


@pytest.mark.parametrize(
    "text",
    [
        "नमस्ते, मुझे मदद चाहिए",
        "मेरे खाते में कितने पैसे हैं?",
        "मेरा कार्ड बंद कर दीजिए",
        "ब्याज दर क्या है?",
        "मुझे अपना बैलेंस जानना है",
        "यह मामला कब हल होगा?",
        "मुझे लोन की जानकारी दीजिए",
        "क्या मैं किसी से बात कर सकता हूँ?",
    ],
)
def test_hindi_first_words_with_marathi_tag(caller, text):
    c = LocalCall(caller.control, caller.entry.customer_id, "hi")
    try:
        c.session.detected = "mr-IN"
        assert not c.select_language(text)
        assert c.session.language == "hi"
        assert c.session.detected is None
        c.session.detected = "mr"
        assert not c.select_language("माझी शिल्लक किती आहे?")
        assert c.session.language == "hi"
        assert c.select_language("मराठीत बोला")
        assert c.session.language == "mr"
    finally:
        c.close()


@pytest.mark.parametrize(
    "text",
    [
        "माझे खाते तपासा",
        "मला मदत करा",
        "व्याजदर किती?",
        "खात्यात पैसे जमा झाले का?",
        "बाकी रक्कम सांगा",
        "कार्ड हरवले आहे",
    ],
)
def test_marathi_first_words_with_markers(caller, text):
    c = LocalCall(caller.control, caller.entry.customer_id, "hi")
    try:
        c.session.detected = "mr"
        assert not c.select_language(text)
        assert c.session.language == "mr"
    finally:
        c.close()
