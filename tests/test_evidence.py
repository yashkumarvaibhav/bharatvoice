import pytest

from dialogue.answers import approved_passages
from dialogue.evidence import check
from dialogue.generation import prefix
from dialogue.grounding import Rejected


def test_prefix_is_complete_and_stable():
    rows = approved_passages()
    lines = prefix().split("KB:\n")[-1].splitlines()
    assert lines == [
        f"[{p['id']}] {' > '.join(p['section'])} :: {p['text'].replace(chr(10), ' ')}"
        for p in rows.values()
    ]


@pytest.mark.parametrize(
    "owner", ["senior", "papa 70", "dad is 68", "I am 60", "पापा ७०", "68-year-old"]
)
def test_fd_column(owner):
    p = approved_passages()["rates-2-0-10"]
    q = f"{owner} FD for 15 months"
    assert "senior" in check(q, p, p["text"], "7.60%")
    for text in ("7.10%", "7.20%", "non-callable 7.60%", "regular 7.60%"):
        with pytest.raises(Rejected):
            check(q, p, p["text"], text)


def test_defaults_and_wrong_scope():
    p = approved_passages()["rates-2-0-10"]
    q = "FD for 15 months"
    assert check(q, p, p["text"], "7.10%") == "domestic callable regular"
    for extra in ("NRE", "NRO", "non-callable", "Altura"):
        with pytest.raises(Rejected):
            check(extra + " " + q, p, p["text"], "7.10%")


def test_quotes_and_units():
    p = {"section": ["Altura Plus"], "text": "Minimum ₹2,00,000 at 5%"}
    check("Altura Plus", p, p["text"], "₹२ लाख")
    for text in ("₹2 crore", "₹5", "5 lakh", "₹3", "5% on 2026-01-01"):
        with pytest.raises(Rejected):
            check("Altura Plus", p, p["text"], text)
    with pytest.raises(Rejected):
        check("Altura", p, p["text"], "5%")
    with pytest.raises(Rejected):
        check("Altura Plus", p, "at 6%", "6%")
