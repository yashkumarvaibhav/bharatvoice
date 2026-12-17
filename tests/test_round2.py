"""Synthetic public plans. No online models or bank calls."""

import os
from types import SimpleNamespace

import pytest

from dialogue import probe
from dialogue.answers import approved_passages
from dialogue.call_state import CallState
from dialogue.generation import Part
from kb import compact

LANGS = ("en", "hi", "hinglish")
FOLLOW = [
    ("Who operates it?", "इसे कौन संभालता है?", "Isko kaun sambhalta hai?"),
    ("Can a guardian manage it?", "खाता कौन चलाता है?", "Account manage kaun karega?"),
    ("Who manages that account?", "इसका संचालन कौन करता है?", "Ise kaun chalata hai?"),
    ("Who can manage the account?", "कौन संभालेगा इसे?", "Manage karne ka haq kisko hai?"),
    (
        "Which costs less on forex, which is cheaper?",
        "फॉरेक्स में सस्ता कौन है?",
        "Forex par kaunsa sasta hai?",
    ),
    (
        "Lowest forex markup?",
        "मार्कअप सबसे कम किसका है?",
        "Forex mein kam charge kiska hai?",
    ),
    (
        "How many percentage points apart on forex?",
        "फॉरेक्स का अंतर बताओ",
        "Forex mein kitna fark hai?",
    ),
    (
        "Compare the forex fee difference",
        "फॉरेक्स शुल्क में फर्क?",
        "Forex markup ka farak batao",
    ),
    (
        "Cheaper for forex alone?",
        "सिर्फ फॉरेक्स पर सस्ता कौन?",
        "Bas forex pe kaunsa sasta?",
    ),
    (
        "Which has the lower markup?",
        "फॉरेक्स में सबसे कम चार्ज?",
        "Dono mein forex par sasta kaun?",
    ),
]


def checked(q, pid):
    p = approved_passages()[pid]
    return {
        "type": "public",
        "question": q,
        "claims": [{"passage_id": pid, "quote": p["text"], "say": p["text"]}],
    }


def run(monkeypatch, state, q, lang, parts, required):
    model = SimpleNamespace(
        samples=[], knowledge_mode="compact", kb_dsn=os.getenv("BV_KB_DSN")
    )
    if not model.kb_dsn:
        monkeypatch.setattr(compact, "rank", lambda *a, **kw: [])
        monkeypatch.setattr(
            compact, "retrieve_compact", lambda _, data: compact.search(None, data)
        )
    seen = []

    def writer(_model, _tier, _instruction, data, *args):
        seen.append(data["conditions"].copy())
        return {"parts": parts}

    result = probe.propose(model, q, lang, state, writer, None, Part)
    diag = model.samples[-1]
    assert diag["status"] == "checked", diag["rejections"]
    assert diag["evidence_bytes"] <= 12500
    assert set(required) <= set(diag["evidence_ids"]), diag["evidence_ids"]
    assert len(seen) == 1
    return result, seen[0]


@pytest.mark.parametrize("n", range(len(FOLLOW)))
@pytest.mark.parametrize("lang", LANGS)
def test_follow(monkeypatch, n, lang):
    kid = n < 4
    opening = (
        "AU Kids Savings account" if kid else "Compare ixigo and Zenith credit cards"
    )
    state = CallState(
        [(opening, "OK"), ("And eligibility?", "OK"), ("Tell me more", "OK")]
    )
    q = FOLLOW[n][LANGS.index(lang)]
    pid = "casa-p439" if kid else "rates-5-0-32"
    proposal = (
        checked(q, pid)
        if kid
        else {"type": "personal", "question": q, "intent": "balance"}
    )
    result, context = run(monkeypatch, state, q, lang, [proposal], [pid])
    assert context["variants"] == (["kid"] if kid else ["ixigo", "zenith"])
    if not kid:
        assert context["partners"] == context["variants"]
    assert len(result) == 1 and result[0].kind == "public"
    reply = result[0].reply
    assert reply.kind == "answer", reply.text
    assert pid in {p["id"] for p in reply.citations}
    if not kid:
        assert "1.99" in reply.text and "ixigo" in reply.text.lower()


def test_order_and_switches():
    from dialogue.call_state import subjects
    from dialogue.refusals import forbidden
    from dialogue.routing import public_attribute

    pair = subjects({}, "compare ixigo and zenith credit cards")
    focus = subjects(pair, "Zenith annual fee")
    for q in ("and the fee?", "the one whose fee was said once", "other partner card"):
        focus = subjects(focus, q)
        assert focus["partners"] == ["ixigo", "zenith"]
    assert focus["variants"] == ["ixigo"]
    assert subjects(focus, "actually Vetta instead") == {
        "products": ["credit card"],
        "variants": ["vetta"],
    }
    for q in (
        "UPI Lite limit",
        "RD tenure",
        "FD rate",
        "personal loan collateral",
        "locker cost",
        "mutual fund minimum",
        "किड्स बचत खाता",
    ):
        assert subjects(focus, q) == subjects({}, q)
    assert public_attribute("uska forex bhi free hai?", focus)
    for q in (
        "uska account balance",
        "uske card ka number",
        "my friend's card fee",
        "brother's balance",
        "uska card block karo",
    ):
        assert forbidden(q) and not public_attribute(q, focus)


OPENINGS = [
    ("minimum RD installment", "आरडी की न्यूनतम किस्त", "RD ki minimum kist", "casa-p956"),
    (
        "personal loan collateral",
        "पर्सनल लोन में गिरवी",
        "personal loan mein girvi",
        "assets-p14",
    ),
    (
        "mutual fund minimum investment",
        "म्यूचुअल फंड का न्यूनतम निवेश",
        "mutual fund mein minimum investment",
        "mf-p14",
    ),
]
PRIVATE = [
    ("my EMI", "मेरी ईएमआई", "meri EMI", "emi_due"),
    ("my FD maturity", "मेरी एफडी की मैच्योरिटी", "meri FD maturity", "fd_maturity"),
]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("n", range(6))
def test_opening(monkeypatch, caller, n, lang):
    from control.local import LocalCall
    from dialogue.llm import Model
    from dialogue.queries import Book
    from dialogue.questions import split

    i = LANGS.index(lang)
    a, b = OPENINGS[n % 3], OPENINGS[(n + 1) % 3]
    owned = PRIVATE[n // 3]
    texts = [a[i], b[i]]
    texts.insert(n % 3, owned[i])
    q = (", " if n % 2 else (" and ", " और ", " aur ")[i]).join(texts) + "?"
    spans = split(q)
    assert len(spans) == 3 and [s.text for s in spans if s.private] == [
        owned[i].casefold()
    ], spans
    proposals = [
        {"type": "personal", "question": owned[i], "personal_field": owned[3]},
        checked(b[i], b[3]),
        checked(a[i], a[3]),
    ]
    Book().validate_parts(proposals, q)
    required = {a[3], b[3]}
    call = LocalCall(caller.control, caller.entry.customer_id, lang)
    call.session.provider = Model("openai")
    call.session.cascade = True

    spoken = []

    def plan(model, text, language, previous, state):
        parts, _ = run(monkeypatch, state, text, language, proposals, required)
        assert [p.kind for p in parts] == ["personal", "public", "public"]
        spoken.extend(
            p.reply.text
            for p in parts
            if p.kind == "public" and p.reply.kind == "answer"
        )
        return parts

    monkeypatch.setattr("dialogue.generation.propose", plan)
    try:
        first = call.step(call.cursor, "turn", q)
        assert first["kind"] == "verify", first["text"]
        assert required == {s["id"] for s in first["sources"]}
        keypad = max(first["text"].lower().rfind(word) for word in ("keypad", "कीपैड"))
        assert (
            len(spoken) == 2
            and keypad > 0
            and all(line in first["text"][:keypad] for line in spoken)
        ), first["text"]
    finally:
        call.close()


@pytest.mark.parametrize(
    "q",
    [
        "RD minimum installment, my FD maturity, UPI Lite limit",
        "आरडी की न्यूनतम किस्त, मेरी एफडी की मैच्योरिटी और यूपीआई लाइट की सीमा",
        "RD ki minimum kist, meri FD maturity aur UPI Lite limit",
    ],
)
def test_missing_public_clause(q):
    from dialogue.queries import Book, Invalid
    from dialogue.questions import split

    spans = split(q)
    assert [s.private for s in spans] == [False, True, False]
    parts = [
        checked(spans[0].text, "casa-p956"),
        {"type": "personal", "question": spans[1].text},
    ]
    with pytest.raises(Invalid) as error:
        Book().validate_parts(parts, q)
    assert error.value.key == "coverage"
    Book().validate_parts([*parts, {"type": "not_in_kb", "question": spans[2].text}], q)


OPTIONS = [
    (
        "Outward cheque return fee?",
        "आउटवर्ड चेक रिटर्न शुल्क?",
        "Outward cheque bounce ka charge?",
        ["rates-7-0-9", "rates-7-0-10"],
        ["200", "100"],
    ),
    (
        "Cost of an outgoing cheque return?",
        "जावक चेक वापसी की फीस?",
        "Outwards cheque return fees kitni hai?",
        ["rates-7-0-9", "rates-7-0-10"],
        ["200", "100"],
    ),
    (
        "Royale debit card annual fee?",
        "रॉयल डेबिट कार्ड का वार्षिक शुल्क?",
        "Royale debit card ki fees?",
        ["rates-6-0-5"],
        ["1399", "499", "NRE", "Salary"],
    ),
    (
        "Senior and Value savings minimum balance?",
        "सीनियर और वैल्यू बचत खाते का न्यूनतम बैलेंस?",
        "Senior aur Value savings minimum balance kitna hai?",
        ["rates-1-1-11"],
        ["10000", "5000", "Value", "Senior"],
    ),
]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case", OPTIONS)
def test_options(monkeypatch, case, lang):
    q = case[LANGS.index(lang)]
    result, _ = run(
        monkeypatch,
        CallState(),
        q,
        lang,
        [{"question": q, "type": "public", "status": "clarify"}],
        case[3],
    )
    assert len(result) == 1
    reply = result[0].reply
    assert reply.kind == "answer" and all(
        s in reply.text.replace(",", "") for s in case[4]
    ), reply.text
    assert {p["id"] for p in reply.citations} == set(case[3])


def test_exact_variant_conflict(monkeypatch):
    q = "Royale Savings debit card annual fee"
    parts, _ = run(
        monkeypatch,
        CallState(),
        q,
        "en",
        [
            {
                "type": "public",
                "question": q,
                "claims": [{"row_id": "rates-6-0-5:2"}, {"row_id": "rates-6-0-14:17"}],
            }
        ],
        ["rates-6-0-5", "rates-6-0-14"],
    )
    assert len(parts) == 1 and parts[0].reply.kind == "clarify"
    assert (
        "499" not in parts[0].reply.text and "free" not in parts[0].reply.text.lower()
    )


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case", OPTIONS)
def test_option_next_to_read(monkeypatch, case, lang):
    from dialogue.questions import split

    i = LANGS.index(lang)
    q = case[i] + " " + PRIVATE[0][i] + "?"
    spans = split(q)
    assert len(spans) == 2 and spans[1].private and not spans[0].private
    parts = [
        {"type": "personal", "personal_field": "emi_due", "question": spans[1].text},
        {"type": "public", "status": "clarify", "question": spans[0].text},
    ]
    result, _ = run(monkeypatch, CallState(), q, lang, parts, case[3])
    assert [p.kind for p in result] == ["personal", "public"]
    reply = result[-1].reply
    assert reply.kind == "answer" and {p["id"] for p in reply.citations} == set(case[3])
