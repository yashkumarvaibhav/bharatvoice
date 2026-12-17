"""SIMULATED product regression checks against the pinned publication."""

from types import SimpleNamespace

import pytest

from dialogue import bound, coverage, probe
from dialogue.answers import approved_passages
from dialogue.call_state import CallState
from dialogue.generation import Part
from tests.test_binding import draft, raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401
from tests.test_public_completion import gap

LANGS = {
    "en": "What is the published {attr} for {name} {product}, including any discount?",
    "hi": "{name} {product} की प्रकाशित {attr} क्या है, छूट सहित?",
    "hinglish": "{name} {product} ka published {attr} discount ke saath kya hai?",
}


@pytest.mark.parametrize("lang", LANGS)
def test_every_published_variant(monkeypatch, lang):
    """Exercise one real attribute per exact variant label, including case aliases."""
    rows = {}
    for r in bound.index()[0].values():
        if r["family"] in {"account", "credit", "debit"} and r["variant"]:
            rows.setdefault((r["product"], r["variant"]), r)
    assert rows
    model = SimpleNamespace(
        knowledge_mode="compact", samples=[], kb_dsn=None, comparison_writer=True
    )
    for (product, name), r in rows.items():
        q = LANGS[lang].format(name=name, product=product, attr=r["attribute"])
        part = draft(q, r["id"])
        assert not coverage.missing_condition(q, part["claims"]), q
        monkeypatch.setattr(
            "kb.compact.retrieve_compact",
            lambda *_, r=r: ("SIMULATED", r["source_passages"]),
        )
        result = probe.propose(
            model,
            q,
            lang,
            CallState(),
            lambda *_, part=part: {"parts": [part]},
            None,
            Part,
        )
        # Some rows still require a location or other material condition.
        assert result and all(
            p.kind == "public" and not p.reply.queue and not p.reply.reason
            for p in result
        ), (q, result)
    for p in approved_passages().values():
        if any(w in p["section"][0].casefold() for w in ("account", "card", "program")):
            for name in p["section"]:
                assert not coverage.missing_condition(
                    LANGS[lang].format(name=name, product="", attr="fee")
                ), name


@pytest.mark.parametrize(
    "lang,q",
    [
        (
            "en",
            "What's the discounted forex markup on the Royale Company Secretary debit card?",
        ),
        ("hi", "रॉयल कंपनी सचिव डेबिट कार्ड पर फॉरेक्स मार्कअप में कितनी छूट है?"),
        (
            "hinglish",
            "Royale Company Secretary debit card ka forex markup discount ke baad kitna hai?",
        ),
    ],
)
def test_named_markup(live, monkeypatch, lang, q):  # noqa: F811
    live.session.language = lang
    fake(monkeypatch, [raw(draft(q, "rates-6-0-11:9"))])
    v = live.step(live.cursor, "turn", q)
    assert (
        v["kind"] == "answer"
        and "1.50%" in v["text"]
        and not v["team"]
        and {p["id"] for p in v["sources"]} == {"rates-6-0-11"}
    ), v["text"]


def claim(q, pid):
    text = approved_passages()[pid]["text"]
    return {
        "type": "public",
        "question": q,
        "claims": [{"passage_id": pid, "quote": text, "say": text}],
    }


@pytest.mark.parametrize("lang", LANGS)
def test_named_account_benefit(live, monkeypatch, lang):  # noqa: F811
    q = LANGS[lang].format(
        name="AU Royale Savings Account for Company Secretaries",
        product="",
        attr="locker rental discount",
    )
    live.session.language = lang
    fake(monkeypatch, [raw(claim(q, "casa-p908"))])
    v = live.step(live.cursor, "turn", q)
    assert (
        v["kind"] == "answer"
        and "50%" in v["text"]
        and "group" in v["text"]
        and not v["team"]
    ), v["text"]


@pytest.mark.parametrize(
    "suffix",
    [
        "extra discount for hospital employees?",
        "कर्मचारी को अलग छूट है?",
        "staff ko extra discount hai?",
    ],
)
def test_extra_employment_condition(live, monkeypatch, suffix):  # noqa: F811
    q = "Royale Company Secretary debit card forex markup " + suffix
    fake(monkeypatch, [raw(draft(q, "rates-6-0-11:9"))])
    v = live.step(live.cursor, "turn", q)
    assert v["team"] and not v["sources"] and "1.50%" not in v["text"], v["text"]


@pytest.mark.parametrize(
    "q,echo",
    [
        ("Who manages a kids account?", "kids account"),
        ("बच्चे का खाता कौन चलाता है?", "बच्चे का खाता"),
        ("Kids account kaun chalata hai?", "Kids account"),
        ("बच्चों का खाता कौन संभालता है?", "guardian management"),
    ],
)
@pytest.mark.parametrize("reverse", [True, False])
def test_no_queue_for_answered_question(live, monkeypatch, q, echo, reverse):  # noqa: F811
    monkeypatch.setattr("kb.compact.missing_fact", lambda *_: None)
    parts = [claim(q, "casa-p439"), gap(echo)]
    fake(monkeypatch, [raw(*(parts[::-1] if reverse else parts))])
    v = live.step(live.cursor, "turn", q)
    assert (
        v["kind"] == "answer"
        and "guardian" in v["text"]
        and not v["team"]
        and not live.plan.unresolved
    ), v["text"]
    assert len(v["outcomes"]) == 1 and v["outcomes"][0]["state"] == "answered"


def test_no_queue_after_checked_row(live, monkeypatch):  # noqa: F811
    monkeypatch.setattr("kb.compact.missing_fact", lambda *_: None)
    q = "Vetta कार्ड का वार्षिक शुल्क कितना है?"
    fake(monkeypatch, [raw(draft(q, "rates-5-0-4:1"), gap("Vetta कार्ड"))])
    v = live.step(live.cursor, "turn", q)
    assert v["kind"] == "answer" and "2,999" in v["text"] and not v["team"], v["text"]


@pytest.mark.parametrize(
    "extra", ["What is the courier tracking deadline?", "बीमा की प्रतीक्षा अवधि कितनी है?"]
)
def test_real_gap_after_answer(live, monkeypatch, extra):  # noqa: F811
    monkeypatch.setattr("kb.compact.missing_fact", lambda *_: None)
    q = "Who manages a kids account?"
    fake(monkeypatch, [raw(claim(q, "casa-p439"), gap(extra))])
    v = live.step(live.cursor, "turn", f"{q} {extra}")
    assert "guardian" in v["text"] and v["team"] and v["kind"] == "acknowledged", v[
        "text"
    ]


def test_human_after_answer(live, monkeypatch):  # noqa: F811
    q = "Who manages a kids account"
    fake(monkeypatch, [raw(claim(q, "casa-p439"))])
    v = live.step(live.cursor, "turn", q + " and connect me to a person")
    assert "guardian" in v["text"] and v["team"] and v["kind"] == "acknowledged", v[
        "text"
    ]
