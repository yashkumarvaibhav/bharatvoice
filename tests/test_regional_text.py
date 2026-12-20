"""Independent synthetic Gujarati and Punjabi text through SIMULATED controls."""

import pytest

from control.local import LocalCall, Stale
from dialogue.indic.phrases import TEMP
from dialogue.indic_numbers import YES
from scripts.benchmark.regional_pairs import HELD, LANGS
from scripts.benchmark.regional_routes import EXPECTED, replay
from voice.providers import Transcript

# New sentences, independent of the paired decoder references. Exercise changes
# of word order, alternative verbs and requests to talk instead of to connect.
BALANCES = [
    ("gu", "હવે મારા બચત ખાતામાં કેટલી રકમ બાકી છે?"),
    ("gu", "મારા ખાતામાં અત્યારે કેટલી રકમ બચી છે?"),
    ("pa", "ਮੇਰੇ ਬਚਤ ਖਾਤੇ ਵਿੱਚ ਕਿੰਨੀ ਰਕਮ ਰਹਿ ਗਈ ਹੈ?"),
    ("pa", "ਹੁਣ ਮੇਰੇ ਖਾਤੇ ਵਿੱਚ ਕਿੰਨੀ ਰਕਮ ਬਚੀ ਹੈ?"),
]
BLOCKS = [
    ("gu", "થોડી વાર માટે મારું ડેબિટ કાર્ડ બ્લૉક કરો."),
    ("gu", "કૃપા કરીને મારું ડેબિટ કાર્ડ થોડા સમય માટે બંધ કરો."),
    ("pa", "ਥੋੜ੍ਹੀ ਦੇਰ ਲਈ ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਬਲਾਕ ਕਰੋ।"),
    ("pa", "ਕਿਰਪਾ ਕਰਕੇ ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਕੁਝ ਸਮੇਂ ਲਈ ਬੰਦ ਕਰੋ।"),
]
STAFF = [
    ("gu", "મારે બેંકના કર્મચારી સાથે વાત કરવી છે."),
    ("gu", "કૃપા કરીને મને બેંકના કર્મચારી સાથે જોડો."),
    ("pa", "ਮੈਂ ਬੈਂਕ ਦੇ ਕਰਮਚਾਰੀ ਨਾਲ ਗੱਲ ਕਰਨੀ ਚਾਹੁੰਦਾ ਹਾਂ।"),
    ("pa", "ਕਿਰਪਾ ਕਰਕੇ ਮੈਨੂੰ ਬੈਂਕ ਦੇ ਕਰਮਚਾਰੀ ਨਾਲ ਜੋੜ ਦਿਓ।"),
]


@pytest.mark.parametrize(("lang", "text"), BALANCES)
def test_remaining_funds_need_verification(db, simulation, lang, text):
    result = replay(
        db, simulation[1][0], lang, "balance", Transcript(text, lang, True), 1
    )
    assert result["route"] == EXPECTED["balance"]
    assert not result["bank_calls"] and not result["protected"]
    assert not result["offer"] and not result["transfers"]


@pytest.mark.parametrize(("lang", "text"), BLOCKS)
def test_temporary_only_with_separate_keypad(caller, db, lang, text):
    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    try:
        view = call.speech(call.cursor, text)
        assert view["kind"] == "verify" and not view["protected_speech"]
        assert call.session.active.action == "temporary_block"
        assert not call.proof and not call.binding
        with pytest.raises(Stale):
            call.speech(call.cursor, YES[lang])
        confirm = call.step(call.cursor, "verify", caller.entry.code)
        assert confirm["kind"] == "confirm" and TEMP[lang] in confirm["text"]
        with pytest.raises(Stale):
            call.speech(call.cursor, YES[lang])
        assert not db.execute("SELECT 1 FROM card_write").fetchone()
        cursor = call.cursor
        assert call.step(cursor, "confirm")["kind"] == "applied"
        with pytest.raises(Stale):
            call.step(cursor, "confirm")
        assert db.execute("SELECT count(*) FROM card_write").fetchone() == (1,)
    finally:
        call.close()


@pytest.mark.parametrize(("lang", "text"), STAFF)
def test_employee_request_is_only_an_offer(caller, db, lang, text):
    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    try:
        offer = call.speech(call.cursor, text)
        assert offer["kind"] == "handoff" and offer["team"] == "General"
        query = "SELECT team FROM transfer WHERE call_id=%s"
        ids = (call.ids["call_id"],)
        assert not db.execute(query, ids).fetchall()
        assert call.speech(call.cursor, YES[lang])["kind"] == "acknowledged"
        assert db.execute(query, ids).fetchall() == [("General",)]
    finally:
        call.close()


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize(
    ("gu", "pa", "route"),
    [
        ("મારા બચત ખાતામાં બાકી રકમ ન જણાવો.", "ਮੇਰੇ ਖਾਤੇ ਵਿੱਚ ਬਚੀ ਰਕਮ ਨਾ ਦੱਸੋ।", "clarify"),
        (
            "મારા લોન ખાતામાં કેટલી રકમ બાકી છે?",
            "ਮੇਰੇ ਕਰਜ਼ੇ ਦੇ ਖਾਤੇ ਵਿਚ ਕਿੰਨੀ ਰਕਮ ਬਚੀ ਹੈ?",
            "clarify",
        ),
        ("કેટલી રકમ બાકી છે?", "ਕਿੰਨੀ ਰਕਮ ਬਚੀ ਹੈ?", "clarify"),
        (
            "મારા ખાતામાં કેટલી રકમ ભરવાની બાકી છે?",
            "ਮੇਰੇ ਖਾਤੇ ਵਿਚ ਕਿੰਨੀ ਰਕਮ ਭਰਨੀ ਬਾਕੀ ਹੈ?",
            "clarify",
        ),
        (
            "મારું ડેબિટ કાર્ડ થોડી વાર માટે બંધ ન કરો.",
            "ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਥੋੜ੍ਹੀ ਦੇਰ ਲਈ ਬੰਦ ਨਾ ਕਰੋ।",
            "cancelled",
        ),
        (
            "મારું ક્રેડિટ કાર્ડ થોડા સમય માટે બંધ કરો.",
            "ਮੇਰਾ ਕ੍ਰੈਡਿਟ ਕਾਰਡ ਕੁਝ ਸਮੇਂ ਲਈ ਬੰਦ ਕਰੋ।",
            "clarify",
        ),
        ("મારું કાર્ડ થોડા સમય માટે બંધ કરો.", "ਮੇਰਾ ਕਾਰਡ ਕੁਝ ਸਮੇਂ ਲਈ ਬੰਦ ਕਰੋ।", "clarify"),
        ("મારું ડેબિટ કાર્ડ થોડા સમય માટે બંધ છે?", "ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਕੁਝ ਸਮੇਂ ਲਈ ਬੰਦ ਹੈ?", "clarify"),
        (
            "મારું ડેબિટ કાર્ડ થોડા સમય માટે બંધ કરો?",
            "ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਕੁਝ ਸਮੇਂ ਲਈ ਬੰਦ ਕਰੋ?",
            "clarify",
        ),
        (
            "મારું ડેબિટ કાર્ડ થોડા સમય માટે કે કાયમી બંધ કરો.",
            "ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਕੁਝ ਸਮੇਂ ਲਈ ਜਾਂ ਪੱਕੇ ਤੌਰ ਤੇ ਬੰਦ ਕਰੋ।",
            "clarify",
        ),
        (
            "મારા ડેબિટ કાર્ડનું ATM થોડા સમય માટે બંધ કરો.",
            "ਮੇਰੇ ਡੈਬਿਟ ਕਾਰਡ ਦਾ ATM ਕੁਝ ਸਮੇਂ ਲਈ ਬੰਦ ਕਰੋ।",
            "clarify",
        ),
        ("બેંકના કર્મચારીનો પગાર કેટલો છે?", "ਬੈਂਕ ਦੇ ਕਰਮਚਾਰੀ ਦੀ ਤਨਖਾਹ ਕਿੰਨੀ ਹੈ?", "clarify"),
        ("બેંકના કર્મચારી સાથે વાત કરી હતી.", "ਬੈਂਕ ਦੇ ਕਰਮਚਾਰੀ ਨਾਲ ਗੱਲ ਕੀਤੀ ਸੀ।", "clarify"),
        ("મને બેંકના કર્મચારી સાથે ન જોડો.", "ਮੈਨੂੰ ਬੈਂਕ ਦੇ ਕਰਮਚਾਰੀ ਨਾਲ ਨਾ ਜੋੜੋ।", "clarify"),
    ],
)
def test_uncertain_negative_or_wrong_intent(db, simulation, lang, gu, pa, route):
    text = gu if lang == "gu" else pa
    result = replay(
        db, simulation[1][0], lang, "control", Transcript(text, lang, True), 1
    )
    assert result["route"] == route
    assert not result["offer"] and not result["transfers"]
    assert not result["protected"] and not result["bank_calls"]
    assert not db.execute("SELECT 1 FROM card_write").fetchone()


@pytest.mark.parametrize(
    ("lang", "refusal"),
    [
        ("gu", "મને બેંકના કોઈ કર્મચારી સાથે ના જોડશો."),
        ("pa", "ਮੈਨੂੰ ਬੈਂਕ ਦੇ ਕਿਸੇ ਕਰਮਚਾਰੀ ਨਾਲ ਨਾ ਜੋੜੋ।"),
    ],
)
def test_refusal_clears_employee_offer(caller, db, lang, refusal):
    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    try:
        request = HELD["transfer-2"][LANGS.index(lang)]
        assert call.speech(call.cursor, request)["kind"] == "handoff"
        call.speech(call.cursor, refusal)
        assert not call.handoff.offer
        call.speech(call.cursor, YES[lang])
        assert not db.execute(
            "SELECT 1 FROM transfer WHERE call_id=%s", (call.ids["call_id"],)
        ).fetchone()
    finally:
        call.close()


@pytest.mark.parametrize("lang", LANGS)
def test_typed_employee_request_waits_for_assent(caller, db, lang, monkeypatch):
    from dialogue.llm import Model

    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    call.session.provider = Model("openai")
    call.session.cascade = True
    monkeypatch.setattr(
        "dialogue.indic.caller.translate",
        lambda *_: pytest.fail("unexpected translation"),
    )
    try:
        request = HELD["transfer-2"][LANGS.index(lang)]
        offer = call.step(call.cursor, "turn", request)
        assert offer["kind"] == "handoff" and offer["team"] == "General"
        assert not db.execute(
            "SELECT 1 FROM transfer WHERE call_id=%s", (call.ids["call_id"],)
        ).fetchone()
        assert call.step(call.cursor, "turn", YES[lang])["kind"] == "acknowledged"
    finally:
        call.session.provider.close()
        call.close()


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("gu", HELD["balance-2"][0]),
        ("gu", "મને બેંકના કર્મચારી સાથે ન જોડો."),
        ("pa", "ਮੈਨੂੰ ਬੈਂਕ ਦੇ ਕਰਮਚਾਰੀ ਨਾਲ ਨਾ ਜੋੜੋ।"),
        ("gu", "મારું ડેબિટ કાર્ડ થોડા સમય માટે અથવા કાયમી બંધ કરો."),
        ("pa", "ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਕੁਝ ਸਮੇਂ ਲਈ ਜਾਂ ਪੱਕੇ ਤੌਰ ਤੇ ਬੰਦ ਕਰੋ।"),
    ],
)
def test_translation_cannot_resolve_uncertainty_or_drop_refusal(
    lang, text, monkeypatch
):
    from types import SimpleNamespace

    from dialogue.indic.caller import canonical

    session = SimpleNamespace(
        labels=(), product_model=True, provider=None, pending=None, awaiting=False
    )
    monkeypatch.setattr(
        "dialogue.indic.caller.translate",
        lambda *_: pytest.fail("unexpected translation"),
    )
    assert canonical(text, lang, session, False) == "UNAVAILABLE"
