"""SIMULATED product-path regressions using synthetic caller turns."""

import pytest

from tests.test_binding import draft, raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401
from tests.test_public_completion import gap


@pytest.mark.parametrize(
    "q,labels",
    [
        (
            "If someone sends me money by IMPS or NEFT, what are the inward charges in both?",
            ["IMPS", "NEFT", "Nil"],
        ),
        ("आईएमपीएस और एनईएफटी से पैसे मिलने पर शुल्क?", ["IMPS", "NEFT"]),
        ("IMPS aur NEFT inward ka charge?", ["IMPS", "NEFT"]),
        ("Is the second cheque return the same as the first?", ["500", "550"]),
        ("पहली और दूसरी चेक वापसी का शुल्क?", ["500", "550"]),
        ("Outward cheque return ka charge?", ["100", "200"]),
        ("Savings cheque return fee?", ["200", "500", "550"]),
        ("NEFT charges?", ["Nil", "₹ 2", "₹ 10"]),
    ],
)
def test_options(live, monkeypatch, q, labels):  # noqa: F811
    fake(monkeypatch, [raw(gap(q))])
    view = live.step(live.cursor, "turn", q)
    assert (
        view["kind"] == "answer"
        and view["sources"]
        and all(x in view["text"] for x in labels)
    ), view["text"]


@pytest.mark.parametrize(
    "follow,compare",
    [
        ("And for Ixigo?", "Which of the two is cheaper?"),
        ("और इक्सिगो?", "दोनों में कौन सस्ता है?"),
        ("Ab Ixigo ke liye batao", "Dono mein cheaper kaunsa?"),
    ],
)
def test_subject(live, monkeypatch, follow, compare):  # noqa: F811
    first = "Vetta forex markup?"
    fake(
        monkeypatch,
        [
            raw(draft(first, "rates-5-0-32:8")),
            raw({"question": follow, "type": "personal", "intent": "card.outstanding"}),
            raw(gap(compare)),
        ],
    )
    for q, labels in [
        (first, ["2.99"]),
        (follow, ["ixigo", "nil"]),
        (compare, ["2.99", "ixigo", "percentage points"]),
    ]:
        v = live.step(live.cursor, "turn", q)
        assert (
            v["kind"] == "answer"
            and all(x in v["text"].lower() for x in labels)
            and not live.plan.pending_reads
        ), v["text"]


@pytest.mark.parametrize("follow", ["And IMPS?", "और आईएमपीएस?", "Aur IMPS?"])
def test_channel(live, monkeypatch, follow):  # noqa: F811
    first = "NEFT charge to send ₹15,000?"
    compare = "Which of the two is cheaper?"
    fake(
        monkeypatch,
        [
            raw(
                {
                    "question": first,
                    "type": "public",
                    "query": {
                        "family": "transfer",
                        "operation": "new",
                        "fact": "fee",
                        "shared": {
                            "channel": ["neft", "NEFT"],
                            "amount": [15000, "₹15,000"],
                            "direction": ["outward", "send"],
                        },
                    },
                }
            ),
            raw(gap(follow)),
            raw(gap(compare)),
        ],
    )
    for q, labels in [
        (first, ["NEFT"]),
        (follow, ["IMPS", "15,000", "₹ 5"]),
        (compare, ["NEFT", "IMPS", "₹3"]),
    ]:
        v = live.step(live.cursor, "turn", q)
        assert v["kind"] == "answer" and all(x in v["text"] for x in labels), v["text"]


@pytest.mark.parametrize(
    "first,row,follow,expected",
    [
        (
            "Royale debit card forex markup?",
            "rates-6-0-11:6",
            "Ab Ivy ke liye batao",
            "0%",
        ),
        ("Zenith+ cash advance fee?", "rates-5-0-27:2", "And for Ixigo?", "500"),
        (
            "Minimum balance for Women savings in urban branches?",
            "rates-1-1-11:1",
            "And for Ivy?",
            "25,00,000",
        ),
    ],
)
def test_new_variant(live, monkeypatch, first, row, follow, expected):  # noqa: F811
    fake(monkeypatch, [raw(draft(first, row)), raw(draft(follow, "rates-5-0-13:1"))])
    assert live.step(live.cursor, "turn", first)["kind"] == "answer"
    v = live.step(live.cursor, "turn", follow)
    assert v["kind"] == "answer" and expected in v["text"], v["text"]


@pytest.mark.parametrize(
    "q,expected",
    [
        (
            "How many points less is Zenith+ forex markup than Altura?",
            "2.50 percentage points",
        ),
        (
            "Altura और Zenith+ के फॉरेक्स मार्कअप में कितने अंक का अंतर है?",
            "2.50 percentage points",
        ),
        (
            "Altura aur Zenith+ forex markup mein kitne points kam?",
            "2.50 percentage points",
        ),
        ("Vetta and AU CA revolving interest difference?", "0.76 percentage points"),
        ("AU CA और Vetta के revolving interest में अंतर?", "0.76 percentage points"),
        (
            "AU CA aur Vetta revolving interest mein kitna fark?",
            "0.76 percentage points",
        ),
        ("Total for two duplicate credit card statements?", "₹200"),
        ("दो डुप्लिकेट क्रेडिट कार्ड स्टेटमेंट का कुल कितना?", "₹200"),
        ("Do duplicate credit card statements ka kul?", "₹200"),
    ],
)
def test_spoken_result(live, monkeypatch, q, expected):  # noqa: F811
    fake(monkeypatch, [raw(gap(q))])
    v = live.step(live.cursor, "turn", q)
    assert v["kind"] == "answer" and expected in v["text"] and v["sources"], v["text"]


@pytest.mark.parametrize(
    "q,row,expected",
    [
        (
            "What is the Platinum Business Current Account debit card annual fee?",
            "rates-6-0-6:2",
            ["499", "zero"],
        ),
        (
            "Zenith+ credit card cash advance ka fee?",
            "rates-5-0-27:2",
            ["Zenith+", "Traverse"],
        ),
        (
            "Women savings का minimum balance क्या है?",
            "rates-1-1-11:1",
            ["urban", "core", "5,000"],
        ),
    ],
)
def test_linked(live, monkeypatch, q, row, expected):  # noqa: F811
    fake(monkeypatch, [raw(draft(q, row))])
    v = live.step(live.cursor, "turn", q)
    assert v["kind"] == "answer" and all(x in v["text"] for x in expected), v["text"]


@pytest.mark.parametrize(
    "q,pid,quote,expected",
    [
        (
            "Can I open Digital savings online?",
            "casa-p161",
            "Fully online account opening",
            "Video KYC",
        ),
        (
            "Digital savings online khol sakte hain?",
            "casa-p198",
            "Start the online application",
            "Video KYC",
        ),
        (
            "Royale savings में लॉकर पर कितनी छूट है?",
            "casa-p5",
            "50% discount",
            "1 locker per family",
        ),
    ],
)
def test_condition(live, monkeypatch, q, pid, quote, expected):  # noqa: F811
    fake(
        monkeypatch,
        [
            raw(
                {
                    "type": "public",
                    "question": q,
                    "claims": [{"passage_id": pid, "quote": quote, "say": quote}],
                }
            )
        ],
    )
    v = live.step(live.cursor, "turn", q)
    assert v["kind"] == "answer" and expected in v["text"], v["text"]
    assert len(v["sources"]) == (2 if "KYC" in expected else 1)


@pytest.mark.parametrize(
    "lang,owned,q,pid,expected",
    [
        (
            "en",
            "My savings balance",
            "Who manages a kid's account?",
            "casa-p439",
            "guardian",
        ),
        (
            "hi",
            "मेरे बचत खाते का बैलेंस बताओ",
            "म्यूचुअल फंड में न्यूनतम निवेश कितना है?",
            "mf-p14",
            "100",
        ),
        (
            "hinglish",
            "Mera savings balance batao",
            "Personal loan ke liye girvi chahiye?",
            "assets-p14",
            "collateral",
        ),
        ("hi", "मेरा बैलेंस कितना है", "बच्चे का खाता कौन चलाता है?", "casa-p439", "guardian"),
        (
            "hinglish",
            "Mera savings balance",
            "Kids account kaun manage karta hai?",
            "casa-p439",
            "guardian",
        ),
    ],
)
def test_mixed(live, monkeypatch, lang, owned, q, pid, expected):  # noqa: F811
    from dialogue.answers import approved_passages
    from voice.early import current_claim

    live.session.language = lang
    caller = owned + {"en": " and ", "hi": " और ", "hinglish": " aur "}[lang] + q
    private = {"type": "personal", "question": owned, "intent": "account.balance"}
    text = approved_passages()[pid]["text"]
    public = {
        "type": "public",
        "question": q,
        "claims": [{"passage_id": pid, "quote": text, "say": text}],
    }
    requests = fake(monkeypatch, [raw(private), raw(private, public)])
    heard = []
    token = current_claim.set(lambda line, *_: heard.append(line))
    try:
        v = live.step(live.cursor, "turn", caller)
    finally:
        current_claim.reset(token)
    assert (
        len(requests) == 2 and v["kind"] == "verify" and v["sources"] and not live.proof
    ), v["text"]
    assert len(heard) == 1 and expected in heard[0] and v["text"].startswith(heard[0])


@pytest.mark.parametrize(
    "q,owned",
    [
        ("रेलवे कर्मचारी को छूट मिलती है", "मेरा सेविंग्स बैलेंस कितना है?"),
        ("Railway employees ko discount milta hai", "Mera savings balance kya hai?"),
    ],
)
def test_unpublished_discount(live, monkeypatch, q, owned):  # noqa: F811
    monkeypatch.setattr("kb.compact.missing_fact", lambda *_: None)
    private = {"type": "personal", "question": owned, "intent": "account.balance"}
    fake(monkeypatch, [raw(private, gap(q))])
    v = live.step(live.cursor, "turn", q + (" और " if "छूट" in q else " aur ") + owned)
    assert (
        v["kind"] == "verify"
        and not v["sources"]
        and not live.proof
        and ("पुष्टि नहीं" in v["text"] or "confirm" in v["text"])
    ), v["text"]


def test_multiple_attributes(live, monkeypatch):  # noqa: F811
    first = "Vetta annual fee and forex markup?"
    follow = "And for Zenith+?"
    fake(
        monkeypatch,
        [raw(draft(first, "rates-5-0-4:1", "rates-5-0-32:8")), raw(gap(follow))],
    )
    v = live.step(live.cursor, "turn", first)
    assert "2.99%" in v["text"] and "2,999" in v["text"], v["text"]
    v = live.step(live.cursor, "turn", follow)
    assert "0.99%" in v["text"] and "annual" in v["text"], v["text"]


@pytest.mark.parametrize(
    "q,expected",
    [
        (
            "For money someone sends me, do IMPS and NEFT both have inward fees?",
            ["IMPS", "NEFT", "Nil"],
        ),
        ("बचत खाते में चेक वापसी का शुल्क पहली और दूसरी बार कितना है?", ["500", "550"]),
        ("IMPS charges for ₹18,000?", ["Inward", "Outward", "₹ 5"]),
    ],
)
def test_complete_one_sentence(live, monkeypatch, q, expected):  # noqa: F811
    fake(monkeypatch, [raw(gap(q))])
    v = live.step(live.cursor, "turn", q)
    assert (
        v["kind"] == "answer"
        and all(x in v["text"] for x in expected)
        and v["text"].count(". ") + v["text"].count("। ") == 0
    ), v["text"]


def test_restricted_summary(live, monkeypatch):  # noqa: F811
    q = "What locker discount is available with Royale savings?"
    fake(
        monkeypatch,
        [
            raw(
                {
                    "type": "public",
                    "question": q,
                    "claims": [
                        {
                            "passage_id": "casa-t1-3",
                            "quote": "Royale = 50% Discount",
                            "say": "50%",
                        }
                    ],
                }
            )
        ],
    )
    v = live.step(live.cursor, "turn", q)
    assert "1 locker per family" in v["text"], v["text"]


def test_split_inward_queries(live, monkeypatch):  # noqa: F811
    q = "What are the inward charges on both IMPS and NEFT?"
    parts = [
        {
            "question": ch,
            "type": "public",
            "query": {
                "family": "transfer",
                "operation": "new",
                "fact": "fee",
                "shared": {
                    "channel": [ch.lower(), ch],
                    "direction": ["inward", "inward"],
                },
            },
        }
        for ch in ("IMPS", "NEFT")
    ]
    fake(monkeypatch, [raw(*parts)])
    v = live.step(live.cursor, "turn", q)
    assert (
        v["kind"] == "answer"
        and v["text"].count("Nil") == 2
        and v["text"].count(".") == 1
    ), v["text"]
