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
    assert not list(choices(approved_passages()[key], q, "en"))


def test_required_exceptions_packed():
    from kb.pack import pack
    from kb.retrieve import retrieve
    from kb.support import SUPPORT

    for q, anchor in [
        ("Vikaas non maintenance charge?", "casa-p309"),
        ("Royale debit card fees?", "rates-6-0-5"),
        ("Kids Savings age?", "casa-p431"),
    ]:
        packed = pack(q, retrieve(q, limit=35))
        ids = [p["id"] for p in packed]
        assert anchor in ids and set(SUPPORT[anchor]) <= set(ids)
        assert list(choices(approved_passages()[anchor], q, "en"))


def test_order_independent_support_and_no_duplicate_substitution():
    q = "Royale savings locker discount?"
    rows = [approved_passages()[key] for key in ("casa-p5", "casa-p37")]
    part = proposal(["casa-p37", "casa-p5"], next(choices(rows[0], q, "en")))
    output = {"claims": [part], "missing": ["discount"]}
    reply = compose(q, "en", rows, output, {})
    assert reply.citations == tuple(rows) and not reply.queue
    part["ids"] = ["casa-p5", "casa-p5"]
    with pytest.raises(Rejected):
        compose(q, "en", rows, output, {})


def test_unmentioned_variant_and_unrelated_benefit():
    assert not list(
        choices(approved_passages()["rates-5-0-3"], "Annual credit card fee?", "en")
    )
    p = approved_passages()["casa-p186"]
    part = proposal(
        [p["id"]],
        [
            "Digital Savings",
            "service",
            p["text"],
            "",
            "Digital Savings offers doorstep cash and cheque pickup.",
        ],
    )
    with pytest.raises(Rejected, match="attribute"):
        compose(
            "Does Digital Savings include a hotel voucher?",
            "en",
            [p],
            {"claims": [part], "missing": []},
            {},
        )


@pytest.mark.parametrize(
    "q",
    [
        "Are museum tickets included with the Vetta card?",
        "Vetta card ke saath free travel milega?",
        "वेट्टा कार्ड के साथ क्या सिनेमा टिकट मिलते हैं?",
    ],
)
def test_fee_cannot_answer_perk_request(q):
    p = approved_passages()["rates-5-0-4"]
    assert not list(choices(p, q, "en"))


def test_missing_fields_cannot_introduce_an_unasked_subject():
    q = "What is the loan tenure for personal loans?"
    p = approved_passages()["assets-p9"]
    part = proposal([p["id"]], next(choices(p, q, "en")))
    reply = compose(q, "en", [p], {"claims": [part], "missing": ["age"]}, {})
    assert "age" not in reply.text and reply.queue is None
    partial = compose(
        q + " What about insurance?",
        "en",
        [p],
        {"claims": [part], "missing": ["insurance"]},
        {},
    )
    assert "insurance" in partial.text and partial.queue == "Loans"
