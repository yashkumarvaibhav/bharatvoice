"""SIMULATED public product checks with synthetic writer proposals."""

import pytest

from tests.test_binding import draft, raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401
from tests.test_public_completion import gap


@pytest.mark.parametrize(
    "lang,q",
    [
        ("en", "Do hospital employees get a personal loan rate discount?"),
        ("hi", "कंपनी के कर्मचारी को पर्सनल लोन में छूट है?"),
        ("hinglish", "Personal loan par staff discount kitna hai?"),
        ("en", "What is the health insurance waiting period for surgery?"),
        ("hi", "बीमा में प्रतीक्षा अवधि कितनी है?"),
        ("hinglish", "Insurance mein kitna wait karna padega?"),
    ],
)
def test_no_substitution(live, monkeypatch, lang, q):  # noqa: F811
    live.session.language = lang
    fake(monkeypatch, [raw(draft(q, "rates-5-0-4:1"))])
    v = live.step(live.cursor, "turn", q)
    assert (
        not v["sources"]
        and v["team"]
        and ("प्रकाशित" if lang == "hi" else "published terms") in v["text"]
    ), v["text"]


@pytest.mark.parametrize(
    "first,amount,channel",
    [
        ("NEFT fee to send ₹2 lakh?", "And for forty thousand?", "And IMPS?"),
        ("NEFT से ₹2 लाख भेजने का शुल्क?", "और चालीस हज़ार?", "और IMPS?"),
        ("NEFT se ₹2 lakh bhejne ka charge?", "Aur 40 hazaar?", "Aur IMPS?"),
    ],
)
def test_direction(live, monkeypatch, first, amount, channel):  # noqa: F811
    fake(monkeypatch, [raw(gap(q)) for q in [first, amount, channel]])
    for q, price in [(first, "₹ 10"), (amount, "₹ 2"), (channel, "₹ 5")]:
        v = live.step(live.cursor, "turn", q)
        assert (
            v["kind"] == "answer" and price in v["text"] and "Inward" not in v["text"]
        ), v["text"]


@pytest.mark.parametrize(
    "q",
    [
        "Compare only sending charges for IMPS and NEFT",
        "NEFT और IMPS से भेजने का शुल्क?",
        "NEFT aur IMPS se bhejne ka charge?",
    ],
)
def test_outgoing(live, monkeypatch, q):  # noqa: F811
    fake(monkeypatch, [raw(gap(q))])
    v = live.step(live.cursor, "turn", q)
    assert (
        v["kind"] == "answer"
        and all(x in v["text"] for x in ["IMPS", "NEFT", "₹ 10", "₹ 15"])
        and "Inward" not in v["text"]
    ), v["text"]
