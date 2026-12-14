import json

import pytest

from kb.extract import OUTPUT, extract
from kb.search import search


def test_corpus():
    rows = list(map(json.loads, OUTPUT.read_text().splitlines()))
    assert rows == list(extract())
    assert len({r["id"] for r in rows}) == len(rows)
    assert len({r["source"] for r in rows}) == 4
    assert {r["page"] for r in rows if r["effective_date"] == "2026-04-23"} == set(
        range(1, 8)
    )
    assert all(r["section"] and r["text"] for r in rows)


@pytest.mark.parametrize(
    "query,key,snippet",
    [
        (
            "minimum balance for Value savings account",
            "rates-1-1-11",
            "10,000 AMB | 5,000 AMB",
        ),
        ("one year FD rate senior citizen", "rates-2-0-9", "6.35% | 6.85%"),
        ("FD rate 36 months", "rates-2-0-14", "7.25% | 7.75%"),
        ("credit card late payment charge", "rates-5-0-29", "15%"),
        ("personal loan processing fee", "rates-3-1-15", "Up to 4%"),
    ],
)
def test_top_hit(query, key, snippet):
    first = search(query)[0]
    assert first["id"] == key
    assert snippet in first["text"]


def test_merged_terms():
    rows = {p["id"]: p for p in map(json.loads, OUTPUT.read_text().splitlines())}
    assert "Up to 22% | Up to 2%" in rows["rates-3-1-13"]["text"]
    assert "Fixed Category" in rows["rates-3-1-13"]["section"]
    assert "Up to 28%" in rows["rates-4-0-2"]["text"]
    assert "Upto 24% p.a. | Upto 3%" in rows["rates-4-0-18"]["text"]


def test_retrieval_replay():
    from scripts.evaluate_kb import REPORT, measure

    assert measure() == json.loads(REPORT.read_text())["after"]


def test_residency_and_bounds():
    assert search("NRE FD 11 months") == []
    assert search("NRE FD 12 months")[0]["id"] == "rates-3-0-3"
    assert search("NRO FD 3 years")[0]["id"] == "rates-2-0-31"
    assert search("FD 121 months") == []
