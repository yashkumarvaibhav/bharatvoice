"""SIMULATED public answer regressions."""

import pytest

from dialogue.queries import Book
from dialogue.query_executor import run


@pytest.mark.parametrize("base", [9999, 10000, 10001, 100000])
@pytest.mark.parametrize(
    "lang,phrase,delta",
    [
        ("en", "and then one rupee more than that", 1),
        (
            "en",
            "and one rupee more than that. Total for both of the two transactions?",
            1,
        ),
        ("en", "and one rupee less than that", -1),
        ("hi", "और उससे एक रुपया ज़्यादा", 1),
        ("hi", "और उससे एक रुपया कम", -1),
        ("hinglish", "aur usse ek rupaya zyada", 1),
        ("hinglish", "aur usse ek rupaya kam", -1),
        ("en", "and one rupee transfer", None),
        ("en", "and a separate ₹1 transfer", None),
        ("hi", "और अलग ₹1 भेजूँ", None),
        ("hinglish", "aur alag ₹1 transfer", None),
        ("en", "or ₹8000 then ₹1 more than that", 0),
        ("hi", "या ₹8000 और उससे एक रुपया कम", 0),
        ("hinglish", "ya ₹8000 aur usse ek rupaya zyada", 0),
    ],
)
def test_relative(base, lang, phrase, delta):
    amount = f"₹{base:,}"
    caller = f"IMPS send {amount} {phrase}"
    raw = {
        "family": "transfer",
        "operation": "compare",
        "fact": "total",
        "shared": {"channel": ["imps", "IMPS"], "direction": ["outward", "send"]},
        "alternatives": [
            {"fields": {"amount": [base, amount]}},
            {"fields": {"amount": [{"base": base, "increment": delta or 1}, phrase]}},
        ],
    }
    book = Book()
    result = run(book, raw, caller, lang, wire=True)
    if delta == 0:
        assert result.field == "amount" and result.reply.text.count("?") == 1
        return
    assert not result.field
    assert [m["amount"] for m in book.entries["transfer_1"].members] == [
        base,
        base + delta if delta else 1,
    ]
    if base == 10000 and delta == 1:
        assert result.rows == ("rates-7-0-6:2", "rates-7-0-6:3")
        assert "₹7.5" in result.reply.text


@pytest.mark.parametrize(
    "rid,valid,unsupported",
    [
        ("rates-7-0-13:1", "cheque book issue", "passbook issue"),
        ("rates-7-0-13:1", "chequebook", "SMS alerts"),
        ("rates-7-0-13:1", "check book", "stop payment"),
        ("rates-5-0-37:1", "duplicate statement", "e-statement"),
        ("rates-5-0-37:1", "physical statement", "demand draft"),
        (
            "assets-p54:1",
            "personal loan interest rate",
            "personal loan discount for hospital employees",
        ),
        (
            "assets-p54:1",
            "personal loan rate",
            "special personal loan rate for airline staff",
        ),
    ],
)
@pytest.mark.parametrize(
    "lang,pattern",
    [
        ("en", "What is the {}?"),
        ("hi", "{} का शुल्क बताएं"),
        ("hinglish", "{} ka charge batao"),
    ],
)
def test_subject_pairs(monkeypatch, rid, valid, unsupported, lang, pattern):
    from dialogue.generation import propose
    from dialogue.llm import Model
    from tests.test_binding import draft, raw
    from tests.test_cache_stream import fake

    for topic, expected in [(unsupported, "not_in_kb"), (valid, "public")]:
        q = pattern.format(topic)
        fake(monkeypatch, [raw(draft(q, rid))])
        parts = propose(Model("openai"), q, lang)
        assert len(parts) == 1 and parts[0].kind == expected, parts
        reply = parts[0].reply
        assert reply.kind == ("answer" if topic == valid else "handoff")
        assert bool(reply.citations) == (topic == valid)


def test_qualifier_survives_narrowed_subject(monkeypatch):
    from dialogue.generation import propose
    from dialogue.llm import Model
    from tests.test_binding import draft, raw
    from tests.test_cache_stream import fake

    q = "Do municipal employees qualify for a special personal loan rate?"
    fake(
        monkeypatch,
        [
            raw(
                draft("personal loan rate", "assets-p54:1"),
                {"question": q, "type": "not_in_kb", "team": "Loans"},
            )
        ],
    )
    parts = propose(Model("openai"), q, "en")
    assert [p.kind for p in parts] == ["not_in_kb"] and not parts[0].reply.citations


@pytest.mark.parametrize(
    "good,bad,pid",
    [
        ("पासबुक", "चेक बुक", "casa-p461"),
        ("passbook", "cheque book", "casa-p461"),
        ("cheque book", "pass book", "casa-p1059"),
        ("AU Royale customers", "रेलवे कर्मचारी", "assets-p46"),
        ("IVY customers", "railway employees", "assets-p46"),
    ],
)
def test_prose_pair(good, bad, pid):
    from dialogue.bound import Rejected, approved_passages, bind

    p = approved_passages()[pid]
    claim = {"passage_id": pid, "quote": p["text"], "say": p["text"]}
    assert bind(claim, {}, f"Discount for {good}?", "en", [])[1] == [pid]
    with pytest.raises(Rejected, match="subject"):
        bind(claim, {}, f"Discount for {bad}?", "en", [])


@pytest.mark.parametrize(
    "lang,gap,specialist,identity,pending",
    [
        ("en", "information I can check here", "specialist", "identity", "pending"),
        ("hi", "जानकारी देख सकती हूँ", "विशेषज्ञ", "पहचान", "बाकी"),
        (
            "hinglish",
            "information check kar sakti hoon",
            "specialist",
            "pehchaan",
            "pending",
        ),
    ],
)
@pytest.mark.parametrize("public", [True, False])
def test_receipt(caller, lang, gap, specialist, identity, pending, public):
    from control.conversation import Conversation
    from control.queue import Handoff
    from dialogue.generation import Part
    from dialogue.probe import offer
    from dialogue.questions import Question
    from dialogue.session import Session

    plan = Conversation(Session(None, lang))
    q = "Is a discount published?" if public else "What is my loan status?"
    item = plan.review_plan(q, [Part(q, "not_in_kb", offer(lang, "Loans"))])[0]
    plan.unresolved = [Question(1, q, False, "loan", team="Loans", checked=item.reply)]
    queue = Handoff(caller.control, caller.entry.call_id)
    intro = queue.observe(plan.transfer("Loans", [], {}))
    assert (gap in intro.text) == public and (specialist in intro.text) == public
    if public:
        assert "(" not in intro.text and "loan" not in intro.text
        if lang == "en":
            assert (
                intro.text
                == "I don't have that detail in the information I can check here. I'll pass your question to a specialist in Loans."
            )
    failed = queue.accept(available=False)
    assert (
        failed.kind == "receipt_pending"
        and pending in failed.text
        and identity not in failed.text
    )
    receipt = queue.accept()
    assert receipt.kind == "acknowledged" and (identity in receipt.text) == (not public)


@pytest.mark.parametrize(
    "lang,q,n",
    [
        ("en", "two copies of a physical statement", 2),
        ("en", "3 copies of a statement", 3),
        ("en", "four duplicate statements", 4),
        ("hi", "दो कॉपी", 2),
        ("hi", "स्टेटमेंट की तीन प्रतियां", 3),
        ("hi", "चार कॉपी का शुल्क", 4),
        ("hinglish", "do copies", 2),
        ("hinglish", "statement ki teen copies ka total", 3),
        ("hinglish", "chaar physical copies", 4),
    ],
)
def test_copy_total(lang, q, n):
    from dialogue.bound import derived, index

    row = index()[0]["rates-5-0-37:1"]
    assert f"{n} × ₹100 = ₹{100 * n}" in derived([row], q, {}, lang)


@pytest.mark.parametrize("lang", ["hi", "en", "hinglish"])
@pytest.mark.parametrize("pid", ["casa-p5", "casa-p908", "casa-p8"])
def test_attached_condition(lang, pid):
    from dialogue.bound import approved_passages, bind

    body = approved_passages()[pid]["text"]
    short = body.split(" (")[0]
    lines, ids, _, _ = bind(
        {"passage_id": pid, "quote": short, "say": short}, {}, "Benefits?", lang, []
    )
    assert body in lines and ids == [pid]


def test_discount_alongside_other_claim():
    from dialogue.coverage import qualified_discount

    other = {"row_id": "rates-5-0-37:1"}
    benefit, sibling = qualified_discount(
        [{"row_id": "casa-t1-3:3"}, other], {"variants": ["Royale"]}
    )
    assert "1 locker per family" in benefit["quote"] and sibling == other


@pytest.mark.parametrize(
    "lang,first,join,second",
    [
        (
            "en",
            "Does a personal loan need collateral",
            " and ",
            "how much discount do municipal employees receive",
        ),
        (
            "hi",
            "पर्सनल लोन के लिए गिरवी चाहिए",
            " और ",
            "नगर निगम के कर्मचारियों को कितनी खास छूट है",
        ),
        (
            "hinglish",
            "Personal loan mein girvi chahiye",
            " aur ",
            "municipal staff ko special discount kitna hai",
        ),
    ],
)
@pytest.mark.parametrize("proposal", ["separate", "echo", "reversed", "nearby"])
def test_independent_qualifiers(monkeypatch, lang, first, join, second, proposal):
    from dialogue.answers import approved_passages
    from dialogue.generation import propose
    from dialogue.llm import Model
    from tests.test_binding import draft, raw
    from tests.test_cache_stream import fake

    q = first + join + second + "?"
    p = approved_passages()["assets-p14"]
    answer = {
        "type": "public",
        "question": first if proposal in ("separate", "nearby") else q,
        "claims": [{"passage_id": p["id"], "say": p["text"], "quote": p["text"]}],
    }
    gap = (
        draft(second, "assets-p54:1")
        if proposal == "nearby"
        else {"type": "not_in_kb", "question": second, "team": "Loans"}
    )
    fake(
        monkeypatch, [raw(gap, answer) if proposal == "reversed" else raw(answer, gap)]
    )
    parts = propose(Model("openai"), q, lang)
    assert sorted(x.kind for x in parts) == ["not_in_kb", "public"]
    supported = next(x.reply for x in parts if x.kind == "public")
    assert (
        supported.kind == "answer"
        and p["text"] in supported.text
        and supported.citations == (p,)
    )
    missing = next(x.reply for x in parts if x.kind == "not_in_kb")
    assert missing.kind == "handoff" and not missing.citations


@pytest.mark.parametrize(
    "extra",
    [
        "add a nominee to the FD",
        "replace the locker key",
        "how long is the UPI cooling period on my account",
        "whose account did my NEFT reach",
        "what are the new account rules",
    ],
)
def test_verified_read_keeps_original_transfer(caller, monkeypatch, extra):
    from control.local import LocalCall
    from dialogue.llm import Model
    from tests.test_binding import raw
    from tests.test_cache_stream import fake

    read = {"question": "my EMI", "type": "personal", "intent": "loan.emi_amount"}
    gap = {"question": extra, "type": "not_in_kb", "team": "General"}
    fake(monkeypatch, [raw(read, gap)])
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        first = call.step(call.cursor, "turn", f"My EMI and {extra}?")
        assert first["kind"] == "verify" and "₹" not in first["text"]
        last = call.step(call.cursor, "verify", caller.entry.code)
        team = last["team"]
        assert last["kind"] == "acknowledged" and "₹" in last["text"]
        reason = call.plan.unresolved[0].topic
        assert last["text"].endswith(
            f"I’ll connect you to {team} for {reason}. {team} received your request. The team will check your identity before helping. You can ask another question while you wait."
        )
    finally:
        call.close()


@pytest.mark.parametrize(
    "q,public",
    [
        ("Who manages a Kids Savings account?", True),
        ("बच्चों का बचत खाता कौन चलाता है?", True),
        ("Kids account kaun manage karta hai?", True),
        ("Add a nominee to an FD", False),
        ("Please replace the locker", False),
        ("What is the cooling period on my account?", False),
        ("Whose account did my NEFT reach?", False),
        ("एफडी में नॉमिनी जोड़ दीजिए", False),
        ("Locker ki chaabi badal do", False),
        ("Transfer kiske account mein gaya?", False),
    ],
)
def test_general_scope(q, public):
    from control.conversation import Conversation
    from dialogue.generation import Part
    from dialogue.probe import offer
    from dialogue.session import Session

    plan = Conversation(Session(None, "en"))
    part = Part(q, "not_in_kb", offer("en", "General"))
    result = plan.review_plan(q.lower(), [part])
    assert result[0].reply.public_gap is public


def test_route_label_does_not_claim_a_matching_caller_clause():
    from dialogue.probe import subject_scope

    caller = "comparing loans. is security needed for a personal loan? what is my emi? do airline employees get special discounts?"
    parts = [
        {"type": "public", "question": caller},
        {"type": "personal", "question": caller},
        {"type": "not_in_kb", "question": "Loans", "team": "Loans"},
    ]
    span = subject_scope(caller, parts, 1)
    assert "security" in span and "employees" not in span
