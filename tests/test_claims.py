import json

import pytest

from dialogue.answers import approved_passages
from dialogue.claims import compose, relevant
from dialogue.grounding import Rejected, checked
from scripts.benchmark.fix1 import OUT
from scripts.benchmark.semantic import measure, proposal


def bundle(parts, missing=""):
    return {"claims": parts, "missing": missing, "clarify": ""}


def test_corruptions_and_paraphrases():
    result = measure()
    assert result == json.loads((OUT / "checker.json").read_text())
    assert result["historical"]["rejected"] == 18
    assert result["rejected"] == len(result["mutations"]) >= 40
    assert result["accepted"] >= 0.90 * len(result["paraphrases"])


def test_retain_independent_claim_and_offer_specific_gap():
    q = "Personal loan tenure and age at application?"
    rows = [approved_passages()[k] for k in ("assets-p9", "assets-p29")]
    parts = [
        proposal(rows[0]["id"], "Repayment tenure is 12 to 60 months.", "tenure"),
        proposal(rows[1]["id"], "Applicants must be at least 65 years old.", "age"),
    ]
    diagnostic = {}
    reply = compose(q, "en", rows, bundle(parts), diagnostic)
    assert reply.queue == "Loans" and reply.citations == (rows[0],)
    assert "65" not in reply.text and "can't verify age" in reply.text
    assert diagnostic == {"rejections": ["quantity"], "partial": True}


def test_missing_attribute_and_support_fail_closed():
    p = approved_passages()["casa-p195"]
    part = proposal(p["id"], "Aadhaar and PAN required.") | {"quote": "Aadhaar and PAN"}
    for q in ("Digital savings documents?", "Digital savings cinema ticket cashback?"):
        with pytest.raises(Rejected):
            compose(q, "en", [p], bundle([part]), {})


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


@pytest.mark.parametrize(
    "q,key",
    [
        ("Kids Savings debit card age?", "casa-p431"),
        ("Kids Savings opening age?", "casa-p409"),
        ("Vikaas non-maintenance charge?", "casa-p307"),
        ("Vetta foreign currency markup fee?", "rates-5-0-4"),
        ("Altura joining fees?", "rates-5-0-2"),
        ("NRE to NRO transfer limit?", "casa-p812"),
        ("Royale savings locker insurance amount?", "casa-p5"),
    ],
)
def test_true_but_adjacent(q, key):
    assert not relevant(q, "", "", approved_passages()[key])


def test_complete_independent_sources_and_no_substitution():
    rows = [approved_passages()[k] for k in ("casa-p5", "casa-p37")]
    parts = [proposal(p["id"], p["text"], "discount") for p in rows]
    reply = compose("Royale savings locker discount?", "en", rows, bundle(parts), {})
    assert {p["id"] for p in reply.citations} == {p["id"] for p in rows}
    with pytest.raises(Rejected):
        compose(
            "Royale savings locker discount?",
            "en",
            rows,
            bundle([parts[0] | {"id": rows[1]["id"]}]),
            {},
        )


@pytest.mark.parametrize(
    "q",
    [
        "Are museum tickets included with the Vetta card?",
        "Vetta card ke saath free travel milega?",
        "वेट्टा कार्ड के साथ क्या सिनेमा टिकट मिलते हैं?",
        "Annual credit card fee?",
    ],
)
def test_fee_cannot_answer_perk_or_unspecified_variant(q):
    assert not relevant(q, "", "", approved_passages()["rates-5-0-4"])


def test_missing_fields_cannot_introduce_an_unasked_subject():
    q = "What is the loan tenure for personal loans?"
    p = approved_passages()["assets-p9"]
    part = proposal(p["id"], "Repayment tenure is 12 to 60 months.", "tenure")
    reply = compose(q, "en", [p], bundle([part], "age"), {})
    assert "age" not in reply.text and reply.queue is None
    partial = compose(
        q + " What about insurance?", "en", [p], bundle([part], "insurance"), {}
    )
    assert "insurance" in partial.text and partial.queue == "Investments & Insurance"
