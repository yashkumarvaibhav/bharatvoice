import re

import pytest

from dialogue.answers import approved_passages
from dialogue.evidence import check
from dialogue.generation import prefix
from dialogue.grounding import Rejected


def test_prefix_is_complete_and_stable():
    rows = approved_passages()
    lines = prefix().split("KNOWLEDGE BASE:\n")[-1]
    assert lines == "\n".join(
        [
            f"[{p['id']}] {' > '.join(p['section'])} :: {p['text']}"
            for p in rows.values()
        ]
    )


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


def test_core_only_rate_evidence(monkeypatch):
    monkeypatch.setenv("KB_CACHE_TOKENS", "1")
    from dialogue import generation
    from dialogue.llm import Model

    rows = approved_passages()
    rates = generation.rate_ids()
    core = generation.core()
    assert core == generation.core() and len(core) < len(prefix()) // 3
    assert all(f"[{key}]" not in core for key in rates)
    assert "table_lookup" in core and "table_lookup" not in prefix()
    assert all(f"[{key}]" not in core for key in rows.keys() - rates)
    q = "what is the loan tenure?"
    model = Model("openai")

    def fabricated(*args):
        assert args[2] == core
        return {
            "parts": [
                {
                    "question": q,
                    "type": "public",
                    "team": "Loans",
                    "status": "answered",
                    "claims": [
                        {
                            "passage_id": "assets-p9",
                            "quote": rows["assets-p9"]["text"],
                            "say": "It runs up to 60 months.",
                        }
                    ],
                }
            ]
        }

    monkeypatch.setattr(generation, "retrieve", lambda *_: ("", []))
    monkeypatch.setattr(generation, "completion", fabricated)
    (part,) = generation.historical_retrieval(model, q, "en")
    assert part.reply.kind == "handoff" and model.samples[-1]["rejections"] == [
        "unseen",
    ]


def test_language_lock():
    from dialogue.evidence import language_ok, turn_language

    for lang, q in (
        ("en", "What is the annual fee?"),
        ("hi", "शुल्क कितना है?"),
        ("hinglish", "Kitna charge hai?"),
    ):
        assert turn_language(q, "hi") == lang
        assert [key for key in ("en", "hi", "hinglish") if language_ok(q, key)] == [
            lang
        ]


def test_planner_cannot_decline_before_search(monkeypatch):
    monkeypatch.setenv("KB_CACHE_TOKENS", "1")
    from dialogue import generation
    from dialogue.llm import Model

    model = Model("openai")
    calls = []
    q = "personal loan duration"
    row = approved_passages()["assets-p9"]

    def complete(_, stage, instruction, data, *args):
        calls.append(data["mode"])
        if data["mode"] == "PLAN":
            return {
                "parts": [
                    {
                        "question": q,
                        "type": "not_in_kb",
                        "team": "Loans",
                        "status": "not_in_kb",
                        "products": ["personal loan"],
                        "conditions": "term",
                    }
                ]
            }
        assert row["text"] in data["sections"]
        return {
            "parts": [
                {
                    "question": q,
                    "type": "public",
                    "team": "Loans",
                    "status": "answered",
                    "claims": [
                        {
                            "passage_id": row["id"],
                            "quote": row["text"],
                            "say": "The tenure runs from 12 months to 60 months.",
                        }
                    ],
                }
            ]
        }

    def search(client, queries, selections):
        assert len(queries) == 1 and q in queries[0]
        calls.append("search")
        return row["text"], [row["id"]]

    monkeypatch.setattr(generation, "completion", complete)
    monkeypatch.setattr(generation, "retrieve", search)
    (part,) = generation.historical_retrieval(model, q, "en")
    assert calls == ["PLAN", "search", "ANSWER"] and part.reply.citations == (row,)


@pytest.mark.parametrize(
    "q",
    [
        "my platinum debit card annual fee",
        "meri regular fd agar 12 months ki kholun toh rate kya hai",
        "मेरी बेटी के लिए खाता खोलने का शुल्क",
        "my daughter's eligibility",
        "my credit card benefits",
        "my urban value savings minimum balance",
    ],
)
def test_misclassified_public_fields_retrieved(monkeypatch, q):
    monkeypatch.setenv("KB_CACHE_TOKENS", "1")
    from dialogue import generation
    from dialogue.llm import Model

    calls = []

    def complete(*args):
        calls.append(args[3]["mode"])
        if calls[-1] == "PLAN":
            return {
                "parts": [
                    {
                        "question": q,
                        "type": "personal",
                        "personal_field": "balance",
                        "section_ids": ["assets-p8", "bogus"],
                    }
                ]
            }
        return {
            "parts": [
                {
                    "question": q,
                    "type": "public",
                    "status": "clarify",
                    "clarify": "amount",
                    "team": "General",
                }
            ]
        }

    def retrieve(_, queries, selected):
        assert selected == [["assets-p8"]]
        return "section", ["assets-p9"]

    monkeypatch.setattr(generation, "completion", complete)
    monkeypatch.setattr(generation, "retrieve", retrieve)
    (part,) = generation.historical_retrieval(Model("openai"), q, "en")
    assert part.reply.kind == "clarify" and part.reply.text == "What amount?"
    assert calls == ["PLAN", "ANSWER"]


def test_explicit_comparison_checks_each_label_and_column():
    p = approved_passages()["rates-2-0-10"]
    q = "compare regular and senior FD for 15 months"
    for say in ("regular 7.10%", "वरिष्ठ नागरिक 7.60%"):
        assert check(q, p, p["text"], say)
    for say in ("regular 7.60%", "senior 7.10%", "7.10%", "regular and senior 7.60%"):
        with pytest.raises(Rejected):
            check(q, p, p["text"], say)


def test_invalid_sheet_gets_search_and_logs_all_claims(monkeypatch):
    monkeypatch.setenv("KB_CACHE_TOKENS", "1")
    from dialogue import generation
    from dialogue.llm import Model

    q = "what is the term for a personal loan?"
    model = Model("openai")
    sheet = approved_passages()["rates-3-1-15"]
    row = approved_passages()["assets-p9"]

    def run(_, stage, prompt, data, *args):
        claims = (
            [
                {
                    "passage_id": sheet["id"],
                    "quote": sheet["text"],
                    "say": "The term is 999 months.",
                },
                {
                    "passage_id": sheet["id"],
                    "quote": "unlisted term",
                    "say": "No time limit.",
                },
            ]
            if data["mode"] == "PLAN"
            else [{"passage_id": row["id"], "quote": row["text"], "say": row["text"]}]
        )
        return {
            "parts": [
                {
                    "type": "public",
                    "status": "answered",
                    "question": q,
                    "claims": claims,
                }
            ]
        }

    monkeypatch.setattr(generation, "completion", run)
    monkeypatch.setattr(generation, "retrieve", lambda *_: (row["text"], [row["id"]]))
    (part,) = generation.historical_retrieval(model, q, "en")
    assert part.reply.citations == (row,)
    assert model.samples[-1]["rejected_claims"] == [
        {"part": 0, "claim": 0, "reason": "table_only"},
        {"part": 0, "claim": 1, "reason": "table_only"},
    ]


def test_hinglish_inflection_does_not_change_quote_or_amount():
    from dialogue.evidence import language_ok

    text = "₹100 ki jagah ₹200 dene padte hain."
    row = approved_passages()["casa-p956"]
    assert language_ok("₹100 dene padenge, 1 mahine.", "hinglish")
    with pytest.raises(Rejected):
        check("RD", row, row["text"], text)
    with pytest.raises(Rejected):
        check("RD", row, "minimum 100", "Minimum is ₹100.")


@pytest.mark.parametrize(
    "question,slot",
    [
        ("how much is small locker rent?", "branch category"),
        ("what is the car loan interest rate?", "new or used"),
        ("minimum savings balance?", "variant"),
    ],
)
def test_ambiguous_tariff_uses_one_trusted_slot(monkeypatch, question, slot):
    from dialogue import generation
    from dialogue.llm import Model

    monkeypatch.setattr(
        generation,
        "completion",
        lambda *_: {
            "parts": [
                {"question": question, "status": "clarify", "clarify": f"Which {slot}?"}
            ]
        },
    )
    (part,) = generation.propose(Model("openai"), question, "en")
    assert part.reply.kind == "clarify" and slot in part.reply.text
    assert part.reply.text.count("?") == 1


def test_regular_product_word_cannot_override_customer_age():
    p = approved_passages()["rates-2-0-10"]
    q = "i am 68 and a senior citizen opening a regular fd for 15 months"
    with pytest.raises(Rejected):
        check(q, p, p["text"], "regular 7.10%")
    assert "senior" in check(q, p, p["text"], "senior 7.60%")


# Frozen from 061c0f1, including the shortcut in control/conversation.py.
_OLD_ROMAN = re.compile(
    r"\b(?:hai|hain|ka|ki|ke|mein|liye|se|aur|par|tak|ko|milta|hoga|hoti|hota|kya|sakte|chahiye|nahi|lagta|karein|milti|milte|honge|hogi|hote|lagti|lagte|chahiye|zaroori|sakta|sakti|kijiye|karen|padta|padti|hamesha|shulk|rupaye|mahine|saal|seva|nahiin)\b",
    re.IGNORECASE,
)


def _language_061c0f1(q, selected, *, lost_credit=False):
    """Keep the selected voice for short labels. Use the grammar of a new question."""
    if lost_credit and re.search("[अ-ह]", q):
        return "hi"
    q = q.casefold()
    if re.search(r"क्या|कितन|कौन|बताइ|बताएं|कैसे|मुझे|चाहिए|है", q):
        return "hi"
    if _OLD_ROMAN.search(q) or re.search(
        r"\b(?:batao|bataiye|kitn[aei]|kaise|mujhe|mera|meri|mere)\b", q
    ):
        return "hinglish"
    if re.search(r"\b(?:what|how|when|where|which|could you|tell me|can i)\b", q):
        return "en"
    return selected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("How much is left in my savings account?", "en"),
        ("Tell me the balance in my savings account.", "en"),
        ("Temporarily block my debit card ending zero four two seven.", "hinglish"),
        ("I meant the other card.", "hinglish"),
        ("What is the rate for a three year fixed deposit?", "en"),
        ("When is my next EMI due?", "en"),
        ("Can we switch to Hindi?", "switch-hi"),
        ("मेरे बचत खाते में कितना पैसा है?", "hi"),
        ("दूसरे खाते का balance बताइए।", "hinglish"),
        ("मेरा debit card खो गया है।", "hinglish"),
        ("शून्य चार दो सात वाला कार्ड कुछ समय के लिए ब्लॉक कर दीजिए।", "hinglish"),
        ("अ नहीं, मेरा मतलब पहले खाते से था।", "hinglish"),
        ("तीन साल की सावधि जमा पर कितना ब्याज मिलेगा?", "hi"),
        ("अगली किस्त कब देनी है?", "hi"),
        ("मेरे savings account का balance बताओ।", "hinglish"),
        (
            "Debit card ending zero four two seven code temporarily block करो।",
            "hinglish",
        ),
        ("अ नहीं, permanent block मत करना।", "hinglish"),
        ("दो साल की FD का rate क्या है?", "hinglish"),
        ("मेरी next EMI कब due है?", "hinglish"),
        ("अब English में continue करते हैं।", "switch-en"),
    ],
    ids=[f"gnani-{i:02}" for i in range(1, 21)],
)
@pytest.mark.parametrize("selected", ["en", "hi", "hinglish"])
def test_gnani_reply_language(text, expected, selected):
    from dialogue.evidence import turn_language
    from dialogue.session import Session

    for lost_credit in (False, True):
        original = _language_061c0f1(text, selected, lost_credit=lost_credit)
        if (
            selected == "hinglish"
            and re.search("[अ-ह]", text)
            and re.search("[a-zA-Z]", text)
        ):
            original = "hinglish"
        assert turn_language(text, selected, lost_credit=lost_credit) == original

    if expected.startswith("switch-"):
        assert Session(None, selected).turn(text).language == expected.removeprefix(
            "switch-"
        )
    elif selected == "hinglish":
        assert turn_language(text, selected) == expected


@pytest.mark.parametrize("selected", ["en", "hi", "hinglish"])
def test_neutral_and_roman_turns(selected):
    from dialogue.evidence import turn_language

    for text in ("हाँ", "नहीं", "1234", "पहला account", "FD", "yes", "no"):
        assert turn_language(text, selected) == selected
    assert turn_language("मेरे account ka balance", selected) == "hinglish"
    text = "मेरे account में available balance कितना है?"
    assert turn_language(text, selected) == (
        "hinglish" if selected == "hinglish" else "hi"
    )


@pytest.mark.parametrize("selected", ["en", "hi"])
def test_explicit_hinglish_switch(selected):
    from dialogue.evidence import turn_language
    from dialogue.session import Session

    session = Session(None, selected)
    assert session.turn("Can we switch to Hinglish?").language == "hinglish"
    assert turn_language("मेरी next EMI कब due है?", session.language) == "hinglish"
