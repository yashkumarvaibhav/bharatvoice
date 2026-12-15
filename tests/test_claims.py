import json

import pytest

from dialogue.answers import approved_passages
from dialogue.claims import choices, compose
from dialogue.grounding import Rejected, checked
from scripts.benchmark.answers import OUT
from scripts.benchmark.semantic import measure, proposal


def test_corruptions_and_paraphrases():
    result = measure()
    assert result == json.loads((OUT / "checker.json").read_text())
    assert result["historical"]["rejected"] == 18
    assert result["rejected"] == len(result["mutations"]) >= 30
    assert result["accepted"] >= 0.90 * len(result["paraphrases"])


def test_retain_independent_claim_and_offer_specific_gap():
    q = "Personal loan tenure and age at application?"
    rows = [approved_passages()[k] for k in ("assets-p9", "assets-p29")]
    parts = [proposal([p["id"]], next(choices(p, q, "en"))) for p in rows]
    parts[1]["value"] = "65 years"
    diagnostic = {}
    reply = compose(q, "en", rows, {"claims": parts, "missing": []}, diagnostic)
    assert reply.queue == "Loans" and reply.citations == (rows[0],)
    assert "65" not in reply.text and "can't verify age" in reply.text
    assert diagnostic == {"rejections": ["relation"], "partial": True}


def test_missing_attribute_and_support_fail_closed():
    p = approved_passages()["casa-p195"]
    part = proposal([p["id"]], next(choices(p, "Digital savings documents?", "en")))
    for q in ("Digital savings documents?", "Digital savings cinema ticket cashback?"):
        with pytest.raises(Rejected):
            compose(q, "en", [p], {"claims": [part], "missing": []}, {})


def test_legacy_floor_and_cap():
    p = approved_passages()["rates-5-0-29"]

    def check(lo, hi):
        draft = (
            f"Late payment charges are 15% of total amount due, floor ₹{lo}, cap ₹{hi}."
        )
        return checked(
            "Credit card late payment fee?",
            "en",
            [p],
            {"parts": [{"id": p["id"], "text": draft}]},
        )

    assert check(10, 1300).citations
    with pytest.raises(Rejected):
        check(1300, 10)
