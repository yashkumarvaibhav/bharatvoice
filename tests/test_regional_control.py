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
