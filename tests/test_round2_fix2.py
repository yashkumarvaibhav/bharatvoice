"""Offline SIMULATED controller and compact retrieval regressions."""

import pytest

from dialogue.questions import split
from tests.test_binding import raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401


@pytest.mark.parametrize(
    "q",
    [
        "Where did my transfer go?",
        "How much did I pay for my NEFT?",
        "I transferred money by RTGS, where did it go and what was deducted?",
        "What penalty was charged on my fixed deposit?",
        "मैंने कल पैसे भेजे, कितने कटे?",
        "मेरी एफडी का जुर्माना कितना था?",
        "Maine IMPS kiya, kitna kata?",
        "Meri FD par penalty kitni thi?",
        "I sent ₹50,000 by NEFT — whose account received it and how much was deducted?",
    ],
)
def test_event(live, monkeypatch, q):  # noqa: F811
    assert all(v.private for v in split(q))
    calls = fake(monkeypatch, [])
    view = live.step(live.cursor, "turn", q)
    assert view["kind"] == "verify" and not calls and not view["sources"], view


def test_published(live, monkeypatch):  # noqa: F811
    public = "what is the published IMPS outward fee for two thousand rupees"
    assert not split(public)[0].private
    fake(
        monkeypatch,
        [
            raw(
                {
                    "type": "public",
                    "question": public,
                    "query": {
                        "family": "transfer",
                        "fact": "fee",
                        "operation": "new",
                        "shared": {
                            "channel": ["imps", "IMPS"],
                            "direction": ["outward", "outward"],
                            "amount": [2000, "two thousand rupees"],
                        },
                    },
                }
            )
        ],
    )
    view = live.step(
        live.cursor, "turn", "What was deducted from my transfer and " + public + "?"
    )
    assert (
        view["kind"] == "verify" and "Published" in view["text"] and view["sources"]
    ), view


@pytest.mark.parametrize(
    "q",
    [
        "And the Planet First FD?",
        "What about Green Fixed Deposit?",
        "और ग्रीन एफडी?",
        "Planet First FD में?",
        "Aur AU Planet First ka?",
        "Green FD mein?",
        "And COVID Shield Deposit?",
        "What is the regular FD minimum amount?",
    ],
)
def test_product(monkeypatch, q):
    from dialogue.call_state import CallState
    from tests.test_round2 import checked, run

    state = CallState(
        [("FD rates", "OK"), ("FD tenure", "OK"), ("minimum amount for an FD", "OK")]
    )
    pid = (
        "casa-p949"
        if "regular" in q
        else "casa-t28-6"
        if "COVID" in q
        else "casa-t28-5"
    )
    parts, frame = run(monkeypatch, state, q, "en", [checked(q, "casa-p949")], [pid])
    reply = parts[0].reply
    assert reply.kind == "answer" and {p["id"] for p in reply.citations} == {pid}, (
        reply,
        frame,
    )
    if pid.endswith("5"):
        assert "5,000" in reply.text and "1,000" not in reply.text


@pytest.mark.parametrize(
    "q,expected",
    [
        ("One rupee more than that", 10001),
        ("Now ₹1 less", 9999),
        ("उससे एक रुपया अधिक", 10001),
        ("और एक रुपया कम", 9999),
        ("usse ek rupaya zyada", 10001),
        ("ab ek rupaya kam", 9999),
        ("a separate ₹1 transfer", 1),
    ],
)
def test_delta(q, expected):
    from dialogue.queries import Book
    from dialogue.query_executor import run

    book = Book()
    base = {
        "family": "transfer",
        "operation": "new",
        "fact": "fee",
        "shared": {
            "channel": ["imps", "IMPS"],
            "direction": ["outward", "send"],
            "amount": [10000, "₹10,000"],
        },
    }
    assert not run(book, base, "IMPS send ₹10,000", "en", wire=True).field
    wrong = {
        "family": "transfer",
        "operation": "revise",
        "ref": "transfer_1",
        "fact": "fee",
        "shared": {"amount": [1, q]},
    }
    answer = run(book, wrong, q, "en", wire=True)
    assert (
        not answer.field and book.entries["transfer_2"].members[0]["amount"] == expected
    ), answer
    if expected == 10001:
        assert answer.rows == ("rates-7-0-6:3",)


@pytest.mark.parametrize(
    "q",
    [
        "I hold a Royale current account, do I pay anything for the Royale debit card?",
        "Is the Royale debit card payment waived for a current account holder?",
        "मेरे पास रॉयल चालू खाता है, रॉयल डेबिट कार्ड के लिए पैसे देने होंगे या छूट है?",
        "रॉयल चालू खाते पर रॉयल डेबिट कार्ड के पैसे लगेंगे?",
        "Mera Royale current account hai, Royale debit card ke paise lagenge?",
        "Royale current account wale ko Royale debit card ke liye dena hoga?",
        "What annual fees are listed for RuPay Classic and Platinum debit cards?",
    ],
)
def test_waiver(live, monkeypatch, q):  # noqa: F811
    fake(monkeypatch, [raw({"type": "not_in_kb", "team": "Cards", "question": q})])
    view = live.step(live.cursor, "turn", q)
    text = view["text"]
    assert view["kind"] == "answer", text
    if "Classic" in q:
        assert "349" in text
    else:
        assert (
            ("zero" in text or "शून्य" in text)
            and "1399" not in text
            and "499" not in text
        ), text
        assert {p["id"] for p in view["sources"]} == {"rates-6-0-5"}


@pytest.mark.parametrize(
    "q",
    [
        "How many percentage points less is the other one?",
        "What is the gap in percentage points?",
        "दूसरे में कितने प्रतिशत अंक कम हैं?",
        "दोनों में कितना अंतर है?",
        "Doosra kitne points kam hai?",
        "Dono mein kitna fark hai?",
        "What is the annual fee difference?",
    ],
)
def test_pair(monkeypatch, q):
    from dialogue.call_state import CallState
    from dialogue.options import carried_comparison
    from tests.test_round2 import run

    state = CallState([("ixigo credit card forex markup", "OK"), ("And Zenith?", "OK")])
    state.remember(["rates-5-0-32:11"])
    if "annual" in q:
        assert all(
            r["attribute"] == "annual fee"
            for r in carried_comparison(q, state.subjects, state, state.last_rows)
        )
        return
    parts, frame = run(
        monkeypatch,
        state,
        q,
        "en",
        [{"type": "not_in_kb", "question": q, "team": "Cards"}],
        ["rates-5-0-32"],
    )
    assert frame["variants"] == ["ixigo", "zenith"] and frame["attributes"] == [
        "markup"
    ]
    assert len(parts) == 1 and "1.99 percentage points" in parts[0].reply.text, parts


@pytest.mark.parametrize(
    "q",
    [
        "Do personal loans require collateral?",
        "Is security needed for a personal loan?",
        "पर्सनल लोन में गिरवी जरूरी है?",
        "पर्सनल लोन के लिए गारंटी चाहिए?",
        "Personal loan mein girvi chahiye?",
        "Personal loan ke liye collateral zaroori hai?",
        "Do personal loans require collateral and what is the locker fee?",
    ],
)
def test_complete(monkeypatch, q):
    from dialogue.call_state import CallState
    from tests.test_round2 import checked, run

    mixed = "locker" in q
    first = q.split(" and ")[0]
    parts, _ = run(
        monkeypatch,
        CallState(),
        q,
        "en",
        [
            checked(first, "assets-p14"),
            {
                "type": "public",
                "status": "clarify",
                "question": "what is the locker fee" if mixed else q,
            },
        ],
        ["assets-p14"],
    )
    assert parts[0].reply.kind == "answer", parts
    assert [p.reply.kind for p in parts] == (
        ["answer", "clarify"] if mixed else ["answer"]
    ), parts
