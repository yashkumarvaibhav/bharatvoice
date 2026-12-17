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


@pytest.mark.parametrize(
    "q,next_q",
    [
        (
            "Which of the two is cheaper on forex?",
            "How many points less than the other?",
        ),
        ("दोनों में विदेशी मुद्रा मार्कअप पर कौन सस्ता है?", "कितने अंक का अंतर है?"),
        ("Dono mein forex par kaunsa sasta hai?", "Kitne points kam?"),
    ],
)
def test_compare(live, monkeypatch, q, next_q):  # noqa: F811
    first = "NOMO forex markup?"
    second = "And SPONT?"
    fake(
        monkeypatch,
        [
            raw(draft(first, "rates-5-0-32:13")),
            raw(gap(second)),
            raw(gap(q)),
            raw(gap(next_q)),
        ],
    )
    for ask in (first, second, q, next_q):
        v = live.step(live.cursor, "turn", ask)
        assert v["kind"] == "answer", v["text"]
        if ask in (q, next_q):
            assert all(x in v["text"] for x in ("NOMO", "SPONT", "2.50")), v["text"]


@pytest.mark.parametrize(
    "q",
    [
        "Which of these three can start with ₹500?",
        "इन तीनों में ₹500 से कौन शुरू हो सकता है?",
        "In teeno mein ₹500 se kaunsa start hoga?",
    ],
)
def test_minimum(live, monkeypatch, q):  # noqa: F811
    first = "Compare FD, RD and mutual funds"
    live.session.public_history.append((first, "FD, RD and mutual funds."))
    fake(monkeypatch, [raw(gap(q))])
    v = live.step(live.cursor, "turn", q)
    assert (
        v["kind"] == "answer"
        and "RD, " in v["text"]
        and "FD, " not in v["text"]
        and "certain schemes" in v["text"]
        and len(v["sources"]) == 3
    ), v["text"]


@pytest.mark.parametrize(
    "q",
    [
        "The one whose charge was said only once?",
        "सिर्फ एक बार शुल्क किसका है?",
        "Ek hi baar fee kiska hai?",
    ],
)
def test_one_time(live, monkeypatch, q):  # noqa: F811
    first = "NOMO joining fee and SPONT annual fee?"
    fake(
        monkeypatch,
        [raw(draft(first, "rates-5-0-24:1", "rates-5-0-25:1")), raw(gap(q))],
    )
    v = live.step(live.cursor, "turn", first)
    assert "199" in v["text"] and "299" in v["text"], v["text"]
    v = live.step(live.cursor, "turn", q)
    assert v["kind"] == "answer" and "199" in v["text"] and "299" not in v["text"], v[
        "text"
    ]


@pytest.mark.parametrize(
    "card,unknown",
    [
        ("What is the Vetta annual fee?", "What is the health insurance waiting time?"),
        ("Vetta का वार्षिक शुल्क क्या है?", "बीमा में प्रतीक्षा अवधि कितनी है?"),
        ("Vetta ka annual fee kya hai?", "Insurance mein waiting period kitna hai?"),
    ],
)
def test_mixed_teams(live, monkeypatch, card, unknown):  # noqa: F811
    from kb import compact

    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([["rates-5-0-4"]])
    )
    monkeypatch.setattr(compact, "missing_fact", lambda *_: None)
    fake(monkeypatch, [raw(gap(card), gap(unknown))])
    v = live.step(live.cursor, "turn", card + " " + unknown)
    assert (
        v["team"] and "2,999" in v["text"] and v["sources"] and not live.plan.choices
    ), v["text"]


@pytest.mark.parametrize(
    "q,unit,total",
    [
        ("Fee for three copies of a credit card statement?", 100, 300),
        ("क्रेडिट कार्ड स्टेटमेंट की दो कॉपी का शुल्क?", 100, 200),
        ("Credit card statement ki do copies ka charge?", 100, 200),
        ("Credit card ke do purane statements kitne ke?", 100, 200),
        ("Credit card par teen baar reward redemption ka charge?", 99, 297),
        ("क्रेडिट कार्ड पर तीन बार रिडेम्प्शन शुल्क?", 99, 297),
        ("Credit card reward redemption fee for three times?", 99, 297),
    ],
)
def test_units(live, monkeypatch, q, unit, total):  # noqa: F811
    fake(monkeypatch, [raw(gap(q))])
    v = live.step(live.cursor, "turn", q)
    assert (
        v["kind"] == "answer"
        and v["sources"]
        and all(f"₹{n}" in v["text"] for n in (unit, total))
    ), v["text"]
