from dialogue.answers import approved_passages
from kb.pack import fields, neighbours, pack
from kb.retrieve import retrieve
from scripts.benchmark.packing import measure


def test_recall_and_qualifiers():
    m = measure()
    assert (
        m["multi"] >= 15
        and m["any35"] >= 0.95 * m["n"]
        and m["sufficient"] >= 0.85 * m["n"]
    )
    for q in ("sawaa saal ki FD", "१५ महीने की एफडी"):
        assert [p["id"] for p in pack(q, retrieve(q, limit=35)) if p["page"] == 2] == [
            "rates-2-0-10"
        ]


def test_boundaries_and_columns():
    rows = approved_passages()
    assert "casa-p953" not in {p["id"] for p in neighbours(rows["casa-p950"])}
    assert fields(rows["rates-2-0-10"])["Senior citizen"] == "7.60%"
    assert fields(rows["rates-4-1-8"])["annual INR C"] == "2800"
    assert "Zero cash" in str(fields(rows["rates-5-0-27"]))
