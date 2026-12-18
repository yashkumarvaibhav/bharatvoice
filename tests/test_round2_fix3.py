"""SIMULATED calls with offline writer responses."""

import pytest

from dialogue.questions import recorded_charge, split
from tests.test_binding import draft, raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401


@pytest.mark.parametrize(
    "q,direction",
    [
        ("What is generally deducted to send ₹10000 by IMPS?", "send"),
        ("What fee will be deducted if I send ₹10000 using IMPS?", "send"),
        ("IMPS से ₹10000 भेजने पर सामान्य शुल्क कितना कटेगा?", "भेजने"),
        ("₹10000 IMPS भेजने पर कितना काटा जाएगा?", "भेजने"),
        ("IMPS se ₹10000 bhejne par kitna katega?", "bhejne"),
        ("Agar ₹10000 IMPS se bheju to general charge kitna katega?", "bheju"),
    ],
)
def test_general(live, monkeypatch, q, direction):  # noqa: F811
    query = {
        "family": "transfer",
        "fact": "fee",
        "operation": "new",
        "shared": {
            "channel": ["imps", "IMPS"],
            "direction": ["outward", direction],
            "amount": [10000, "₹10000"],
        },
    }
    fake(monkeypatch, [raw({"type": "public", "question": q, "query": query})])
    view = live.step(live.cursor, "turn", q)
    assert view["kind"] == "answer" and "2.5" in view["text"], view["text"]
    assert not recorded_charge(q) and not split(q)[0].private


@pytest.mark.parametrize(
    "q",
    [
        "How much was deducted?",
        "कितने कटे?",
        "kitna kata?",
        "What is the general charge for a transfer?",
    ],
)
def test_no_owner(q):
    assert not recorded_charge(q)


@pytest.mark.parametrize(
    "q",
    [
        "How much was deducted from my NEFT transfer yesterday?",
        "कल मेरे IMPS से कितने कटे?",
        "Kal mere NEFT par kitna kata?",
    ],
)
def test_actual(live, monkeypatch, q):  # noqa: F811
    calls = fake(monkeypatch, [])
    view = live.step(live.cursor, "turn", q)
    assert view["kind"] == "verify" and not calls and not view["sources"]


@pytest.mark.parametrize(
    "q",
    [
        "Does the usual ₹777 fee apply to a Platinum debit card with a Platinum Business Current Account?",
        "With a Platinum Business Current Account, do I also have to pay ₹499 for the Platinum debit card?",
        "I have a Platinum Business Current Account, is the standard Platinum debit card fee waived?",
        "Platinum Business Current Account पर Platinum debit card के लिए ₹499 देने होंगे?",
        "Platinum Business Current Account है, Platinum debit card का सामान्य शुल्क लगेगा?",
        "Platinum Business Current Account hai, Platinum debit card ke liye ₹499 dena hoga?",
        "Platinum Business Current Account par Platinum debit card ki standard fee lagegi?",
    ],
)
def test_contrast(live, monkeypatch, q):  # noqa: F811
    fake(monkeypatch, [raw(draft(q, "rates-6-0-6:2"))])
    view = live.step(live.cursor, "turn", q)
    text = view["text"]
    assert (
        view["kind"] == "answer"
        and "499" in text
        and "Platinum Business Current Account" in text
        and any(
            s in text
            for s in ("zero", "शून्य", "no charge", "कोई शुल्क नहीं", "koi charge nahi")
        )
    ), text
    assert "777" not in text
    assert {p["id"] for p in view["sources"]} == {"rates-6-0-6"}
