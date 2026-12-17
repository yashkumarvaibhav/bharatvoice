"""Adversarial SIMULATED proposals, independent of recorded calls."""

from decimal import Decimal

import pytest

from dialogue.queries import Book, Invalid, Term, checked
from dialogue.query_executor import run


@pytest.mark.parametrize("lang", range(3))
@pytest.mark.parametrize(
    "key,expressions,expected",
    [
        ("tenure", ("two and a half years", "ढाई साल", "dhai saal"), 30),
        ("tenure", ("fifteen months", "सवा साल", "sawa saal"), 15),
        ("tenure", ("one and a half years", "डेढ़ साल", "dedh saal"), 18),
        ("tenure", ("twenty one months", "पौने दो साल", "paune do saal"), 21),
        ("tenure", ("half a year", "आधा साल", "adha saal"), 6),
        ("amount", ("two lakh rupees", "दो लाख रुपये", "do lakh rupaye"), 200000),
        ("amount", ("one and a half lakh", "डेढ़ लाख", "dedh lakh"), 150000),
        ("age", ("sixty five years old", "उम्र पैंसठ साल", "umar painsath saal"), 65),
        ("quantity", ("three times", "तीन बार", "teen baar"), 3),
        (
            "percentage",
            ("two and a half percent", "ढाई प्रतिशत", "dhai pratishat"),
            Decimal("2.5"),
        ),
    ],
)
def test_proposed_and_near_miss(key, expressions, expected, lang):
    text = expressions[lang]
    for n in (expected, expected + 1):
        value = (
            {"value": n, "unit": "month"}
            if key == "tenure"
            else {"identical": n}
            if key == "quantity"
            else n
        )
        assert checked("deposit", key, [value, text], text, None, wire=True) == (
            Term(expected, 0) if key == "tenure" else expected
        )
        # D-093 supersedes the 07n rejection of partial numerical evidence.
        marked = set()
        assert checked(
            "deposit",
            key,
            [value, text.split()[0]],
            text,
            None,
            wire=True,
            model_read=marked,
        ) == (Term(n, 0) if key == "tenure" else n)
        assert marked == {key}


@pytest.mark.parametrize("words", ["two more days", "दो दिन और जोड़ें", "do din badhao"])
def test_relative_term(words):
    assert checked(
        "deposit",
        "tenure",
        [{"add": {"value": -3, "unit": "month"}}, words],
        words,
        Term(12, 0),
    ) == Term(12, 2)


@pytest.mark.parametrize("words", ["500 less", "५०० कम", "500 kam"])
def test_relative_amount(words):
    assert checked("transfer", "amount", [{"add": 501}, words], words, 10000) == 9500
    with pytest.raises(Invalid):
        checked("transfer", "amount", [{"add": 501}, words], words, None)


@pytest.mark.parametrize(
    "words", ["I am sixty five", "मेरी उम्र पैंसठ है", "meri umar 65 hai"]
)
def test_age_omission(words):
    q = {"family": "deposit", "fact": "rate", "operation": "new"}
    assert Book().resolve(q, words, wire=True).members[0]["age"] == 65


def test_multiple_terms_require_choice():
    q = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {
            "tenure": [{"unit": "month", "value": 18}, "two years or three years"]
        },
    }
    reply = run(Book(), q, "two years or three years", "en", wire=True).reply
    assert reply.text.count("?") == 1 and "%" not in reply.text


def transfer(words, **fields):
    return {
        "family": "transfer",
        "fact": "fee",
        "operation": "new",
        "shared": {
            "direction": ["outward", words],
            "channel": ["imps", words],
            **fields,
        },
    }


@pytest.mark.parametrize(
    "language,send,join,count",
    [
        ("en", "send by IMPS", "and another", "three times"),
        ("hi", "IMPS से भेजें", "और फिर", "तीन बार"),
        ("hinglish", "IMPS se bhejo", "aur phir", "teen baar"),
    ],
)
@pytest.mark.parametrize("second,total", [("₹10,001", "₹7.5"), ("₹10,000", "₹5")])
def test_ordered_occurrences(language, send, join, count, second, total):
    from dialogue.cache_writer import public_only
    from dialogue.operands import prompt

    text = public_only(f"{send} ₹10,000 {join} {second}", planning=True)
    assert (
        second in text
        and "AMOUNT_1=10000" in prompt(text)
        and "AMOUNT_2=" in prompt(text)
    )
    refs = {"AMOUNT_1": "transaction", "AMOUNT_2": "transaction"}
    q = transfer(send) | {
        "operation": "compare",
        "fact": "total",
        "amount_roles": refs,
        "alternatives": [{"fields": {"amount": k}} for k in refs],
    }
    result = run(Book(), q, text, language, wire=True)
    assert total in result.conclusion and len(result.rows) == 2
    q["alternatives"][1]["fields"]["amount"] = "AMOUNT_1"
    assert not run(Book(), q, text, language, wire=True).rows
    collapsed = transfer(send, amount="AMOUNT_1", quantity=[{"identical": 2}, text]) | {
        "fact": "total",
        "amount_roles": refs,
    }
    assert not run(Book(), collapsed, text, language, wire=True).rows
    words = f"{send} ₹10,000 {count}"
    q = transfer(send, amount="AMOUNT_1", quantity=[{"identical": 4}, count]) | {
        "fact": "total",
        "amount_roles": {"AMOUNT_1": "transaction"},
    }
    assert "₹7.5" in run(Book(), q, words, language, wire=True).conclusion


@pytest.mark.parametrize(
    "fee,increment,instead",
    [
        ("was the fee ₹5?", "increase by ₹1", "make that ₹10,001 instead"),
        ("शुल्क ₹5 था?", "₹1 बढ़ाओ", "इसके बजाय ₹10,001"),
        ("fee ₹5 thi?", "₹1 badhao", "ab ₹10,001 karo"),
    ],
)
def test_roles(fee, increment, instead):
    b = Book()
    text = "send IMPS ₹10,000"
    q = transfer("send IMPS", amount="AMOUNT_1") | {
        "amount_roles": {"AMOUNT_1": "transaction"}
    }
    assert run(b, q, text, "en", wire=True).rows

    def change(role, **updates):
        return {
            "family": "transfer",
            "operation": "revise",
            "fact": "fee",
            "shared": updates,
            "amount_roles": {"AMOUNT_1": role},
        }

    assert not run(
        b, change("transaction", amount="AMOUNT_1"), fee, "en", wire=True
    ).rows
    assert b.serial == 1
    assert (
        "₹10,001"
        in run(
            b, change("replacement", amount="AMOUNT_1"), instead, "en", wire=True
        ).reply.text
    )
    assert (
        "₹10,002"
        in run(
            b,
            change("increment", amount={"add": "AMOUNT_1"}),
            increment,
            "en",
            wire=True,
        ).reply.text
    )


def test_no_money_directory_for_sensitive_digits():
    from dialogue.cache_writer import public_only
    from dialogue.operands import prompt

    for text in (
        "account number ₹10,001",
        "OTP fee ₹10,000",
        "IMPS ₹1234567890",
        "₹12,345,678",
        "FD ₹10,000 number ending 123456",
    ):
        assert not prompt(public_only(text, planning=True))


def test_base_increment():
    words = "send IMPS ₹10,000 plus ₹1"
    q = transfer("send IMPS", amount={"base": "AMOUNT_1", "increment": "AMOUNT_2"}) | {
        "amount_roles": {"AMOUNT_1": "base", "AMOUNT_2": "increment"}
    }
    assert Book().resolve(q, words, wire=True).members[0]["amount"] == 10001


@pytest.mark.parametrize(
    "lang,age,regular,senior,term",
    [
        ("en", "age", "regular", "senior", "fifteen months"),
        ("hi", "उम्र", "सामान्य", "वरिष्ठ", "पंद्रह महीने"),
        ("hinglish", "umar", "regular", "senior", "15 mahine"),
    ],
)
@pytest.mark.parametrize("offset", [-1, 0, 6])
def test_published_age_rule(lang, age, regular, senior, term, offset):
    from dialogue.conditions import senior_rule

    threshold, source = senior_rule()
    words = f"FD {age} {threshold + offset}, {term}"
    q = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {"tenure": [{"value": 15, "unit": "month"}, term]},
    }
    reply = run(Book(), q, words, lang, wire=True).reply
    assert ("7.60%" if offset >= 0 else "7.10%") in reply.text
    assert source["id"] in {p["id"] for p in reply.citations}
    other = regular if offset >= 0 else senior
    for category in (
        {},
        {"customer_category": ["regular" if offset >= 0 else "senior", other]},
    ):
        b = Book()
        result = run(
            b,
            q | {"shared": q["shared"] | category},
            words + " " + other,
            lang,
            wire=True,
        )
        assert result.field == "customer_category" and result.reply.text.count("?") == 1
        assert "%" not in result.reply.text and b.serial == 0


@pytest.mark.parametrize("product", ["FCNR", "NRE", "NRO"])
@pytest.mark.parametrize(
    "lang,next_term", [("en", "two years"), ("hi", "दो साल"), ("hinglish", "do saal")]
)
def test_retain_product_not_defaults(product, lang, next_term):
    book = Book()
    start = (
        f"{product} one year ₹15,000"
        if product != "FCNR"
        else "FCNR one year USD 15,000"
    )
    q = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {
            "tenure": [{"unit": "year", "value": 1}, "one year"],
            "amount": "AMOUNT_1",
        },
        "amount_roles": {"AMOUNT_1": "principal"},
    }
    if product == "FCNR":
        q["shared"]["currency"] = ["usd", "USD"]
    assert run(book, q, start, lang, wire=True).rows
    q = {
        "family": "deposit",
        "operation": "new",
        "fact": "rate",
        "shared": {
            "tenure": [{"value": 2, "unit": "year"}, next_term],
            "residency": ["domestic", next_term],
        },
    }
    out = run(book, q, next_term, lang, wire=True)
    assert out.rows and product in out.reply.text
    entry = book.entries["deposit_2"]
    assert entry.members[0]["residency"] == product.lower()
    assert entry.inherited[0].keys() == (
        {"residency", "amount", "currency"}
        if product == "FCNR"
        else {"residency", "amount"}
    )
    assert not (entry.offers[0].keys() & entry.inherited[0].keys())


def test_uncertain_is_a_block_and_age_is_recomputed():
    b = Book()
    q = {
        "family": "deposit",
        "fact": "rate",
        "operation": "new",
        "shared": {"callable": "uncertain"},
    }
    b.save(b.resolve(q, "age 64"))
    proj = b.projection()[0]
    assert proj["inferred"] == [{"customer_category": "senior"}] and proj[
        "uncertain"
    ] == [["callable"]]
    q["shared"] = {"tenure": [{"unit": "month", "value": 15}, "15 months"]}
    e = b.resolve(q, "15 months")
    assert e.inherited == ({"age": "deposit_1"},) and e.uncertain(0) == ["callable"]


@pytest.mark.parametrize("words", ["annual fee", "सालाना शुल्क", "saalana fee"])
def test_typed_directory(words, monkeypatch):
    from dialogue import answers
    from dialogue.handles import Directory
    from kb.compact import pack

    evidence, _ = pack([["rates-6-0-6", "assets-p9"]])
    first = Directory()
    second = Directory()
    rendered = first.render(evidence)
    second.render(evidence)

    def select(directory, key, handle):
        c = {key: handle}
        directory.decode([{"question": words, "claims": [c]}])
        return c[key]

    a, b = [k for k, v in first.cells.items() if v.startswith("rates-6-0-6:")]
    passage = next(k for k, v in first.passages.items() if v == "rates-6-0-6")
    prose = next(k for k, v in first.passages.items() if v == "assets-p9")
    assert a in rendered and b in rendered and passage in rendered
    assert select(first, "row_id", b) == "rates-6-0-6:2"
    assert select(first, "passage_id", prose) == "assets-p9"
    for directory, key, value in [
        (first, "row_id", passage),
        (first, "passage_id", passage),
        (first, "passage_id", a),
        (second, "row_id", b),
        (second, "passage_id", prose),
        (first, "row_id", "F999"),
        (first, "row_id", "rates-5-0-37:1"),
    ]:
        with pytest.raises(Invalid):
            select(directory, key, value)
    monkeypatch.setattr(answers, "DIGEST", "stale")
    with pytest.raises(Invalid):
        select(first, "row_id", a)


@pytest.mark.parametrize(
    "lang,words",
    [("en", "fifteen months"), ("hi", "पंद्रह महीने"), ("hinglish", "pandrah mahine")],
)
@pytest.mark.parametrize("failure", ["timeout", "bad_json", "400"])
def test_real_writer_fallback(lang, words, failure, monkeypatch):
    import json
    from time import monotonic
    from unittest.mock import patch

    import httpx

    from app.live import product_writer
    from dialogue.generation import propose
    from dialogue.probe import COMPACT_SYSTEM
    from kb.compact import pack
    from tests.test_cache_stream import fake
    from voice.early import current_claim

    reply = json.dumps(
        {
            "query": {
                "family": "deposit",
                "operation": "new",
                "fact": "rate",
                "shared": {"tenure": [{"unit": "month", "value": 14}, words]},
            }
        }
    )
    problem = {"timeout": httpx.ReadTimeout("timeout"), "bad_json": "{", "400": 400}[
        failure
    ]
    requests = fake(monkeypatch, [problem, reply])
    model = product_writer("mock")
    heard = []
    marker = current_claim.set(lambda s, *_: heard.append(s))
    try:
        start = monotonic()
        with patch("kb.compact.retrieve_compact", return_value=pack([["assets-p9"]])):
            (part,) = propose(model, "FD " + words, lang)
        assert monotonic() - start <= model.writer_deadline
        assert "7.10%" in part.reply.text and heard == [part.reply.text]
        assert [r["model"] for _, r in requests] == ["gpt-6-luna", "muse-ember-1.1"]
        for _, r in requests:
            # No response schema or tool schemas. Both providers allow 10 levels.
            assert r["response_format"] == {"type": "json_object"} and "tools" not in r
            assert r["messages"][0]["content"] == COMPACT_SYSTEM
        primary, ember = [d for d in model.samples if d["stage"] == "writer"]
        assert primary["available_ms"] <= 3801
        assert ember["status"] == "ok" and ember["remaining_ms"] > 0
        assert ember["available_ms"] <= primary["remaining_ms"] + 1
        if failure == "400":
            assert primary["http_status"] == 400
    finally:
        model.close()
        current_claim.reset(marker)


def test_error_allowlist():
    import httpx

    from dialogue.cache_writer import provider_failure

    for param in ("response_format", "secret-stub"):
        r = httpx.Response(
            400,
            json={
                "error": {
                    "type": "invalid_request_error",
                    "message": "secret-stub",
                    "param": param,
                }
            },
        )
        details = provider_failure(
            httpx.HTTPStatusError(
                "secret-stub",
                request=httpx.Request("POST", "https://example.invalid"),
                response=r,
            )
        )
        assert details == {
            "http_status": 400,
            "error_type": "invalid_request_error",
            "parameter": param if param == "response_format" else None,
        }
