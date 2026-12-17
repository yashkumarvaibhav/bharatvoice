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
