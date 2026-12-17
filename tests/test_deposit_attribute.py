"""SIMULATED compact product turns with deliberately misbound writer proposals."""

import pytest

from tests.test_binding import draft, raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401


def query(q, fact):
    return {
        "type": "public",
        "question": q,
        "query": {"family": "deposit", "operation": "new", "fact": fact},
    }


@pytest.mark.parametrize(
    "q",
    [
        "What is the minimum tenure for a fixed deposit?",
        "सावधि जमा की न्यूनतम अवधि कितनी है?",
        "FD ki minimum avadhi kya hai?",
        "FD ki muddat?",
        "Minimum FD term?",
        "What is the shortest FD duration?",
        "FD deposit period?",
        "For a 60 year old what is the minimum FD tenure?",
        "FD ki minimum awadhi?",
    ],
)
def test_tenure(live, monkeypatch, q):  # noqa: F811
    fake(monkeypatch, [raw(query(q, "minimum"))])
    v = live.step(live.cursor, "turn", q)
    assert [p["id"] for p in v["sources"]] == ["casa-p948"], v["text"]
    assert "7" in v["text"] and "10" in v["text"] and "1,000" not in v["text"]


@pytest.mark.parametrize(
    "q,pid",
    [
        ("What is the minimum deposit for an FD?", "casa-t28-1"),
        ("सावधि जमा की न्यूनतम राशि?", "casa-t28-1"),
        ("FD ki minimum rakam?", "casa-t28-1"),
        ("Minimum RD instalment?", "casa-t28-2"),
        ("आवर्ती जमा की न्यूनतम राशि?", "casa-t28-2"),
        ("RD ki minimum rashi?", "casa-t28-2"),
        ("RD mein kitna jama karna hoga?", "casa-t28-2"),
        ("Minimum FCNR balance?", "casa-t28-3"),
        ("एफसीएनआर की न्यूनतम राशि?", "casa-t28-3"),
        ("FCNR ki minimum rakam?", "casa-t28-3"),
    ],
)
def test_amount(live, monkeypatch, q, pid):  # noqa: F811
    fake(monkeypatch, [raw(query(q, "tenure"))])
    v = live.step(live.cursor, "turn", q)
    assert [p["id"] for p in v["sources"]] == [pid], v["text"]


@pytest.mark.parametrize(
    "q",
    [
        "Minimum recurring deposit term?",
        "आवर्ती जमा की न्यूनतम अवधि?",
        "RD ki muddat?",
        "FCNR deposit duration?",
        "एफसीएनआर की अवधि?",
        "FCNR ka period?",
        "Minimum age for an FD?",
        "सावधि जमा का शुल्क?",
        "FD ki minimum umar?",
    ],
)
def test_missing(live, monkeypatch, q):  # noqa: F811
    fake(monkeypatch, [raw(draft(q, "casa-t28-2:1"))])
    v = live.step(live.cursor, "turn", q)
    assert not v["sources"] and "published" in v["text"].lower(), v["text"]


def test_both(live, monkeypatch):  # noqa: F811
    q = "Minimum amount and duration for an FD?"
    fake(monkeypatch, [raw(query(q, "minimum"))])
    v = live.step(live.cursor, "turn", q)
    assert {p["id"] for p in v["sources"]} == {"casa-p948", "casa-t28-1"}, v["text"]


def test_rate(live, monkeypatch):  # noqa: F811
    q = "FD rate for a tenure of 1 year?"
    proposal = query(q, "minimum")
    proposal["query"]["shared"] = {"tenure": [{"value": 1, "unit": "year"}, "1 year"]}
    fake(monkeypatch, [raw(proposal)])
    v = live.step(live.cursor, "turn", q)
    assert "%" in v["text"] and "1,000" not in v["text"], v["text"]


@pytest.mark.parametrize(
    "q",
    [
        "FD ki avadhi?",
        "Minimum term for a fixed deposit?",
        "सावधि जमा की अवधि?",
        "Savadhi jama ki muddat?",
    ],
)
def test_passage(live, monkeypatch, q):  # noqa: F811
    quote = "Minimum deposit amount: Rs 1,000."
    claim = {"passage_id": "casa-p949", "quote": quote, "say": quote}
    fake(monkeypatch, [raw({"question": q, "type": "public", "claims": [claim]})])
    v = live.step(live.cursor, "turn", q)
    assert [p["id"] for p in v["sources"]] == ["casa-p948"], v["text"]
