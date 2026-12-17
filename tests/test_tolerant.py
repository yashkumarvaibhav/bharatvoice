"""Synthetic multilingual counterexamples to the 07n planner boundary."""

import pytest

from dialogue.handles import Directory
from dialogue.queries import Book, Conflict, Invalid, Term
from dialogue.query_executor import run
from kb.compact import pack

LANGS = ("en", "hi", "hinglish")


def plan(family="deposit", fact="rate", **fields):
    return {"family": family, "fact": fact, "operation": "new", "shared": fields}


def period(n, unit="month"):
    return {"unit": unit, "value": n}


@pytest.mark.parametrize("question", ["yearly cost", "साल का खर्च", "saal ka kharcha"])
def test_unique_and_stale_handles(question):
    evidence, _ = pack([["rates-5-0-37", "rates-6-0-6"]])
    old, d = Directory(), Directory()
    for directory in (old, d):
        directory.render(evidence)

    def lookup(key, value):
        c = {key: value}
        d.decode([{"question": question, "claims": [c]}])
        return c["row_id"]

    def handle(entries, identity):
        return next(h for h, r in entries.items() if r == identity)

    pid = "rates-5-0-37"
    single = handle(d.passages, pid)
    rid = pid + ":1"
    cell = handle(d.cells, rid)
    multi = handle(d.passages, "rates-6-0-6")
    assert lookup("row_id", cell + ":1") == rid
    assert lookup("row_id", single) == lookup("passage_id", single) == rid
    assert lookup("row_id", pid) == lookup("row_id", rid) == rid
    assert lookup("row_id", multi + ":2") == "rates-6-0-6:2"
    for v in (
        multi,
        multi + ":999",
        handle(old.cells, rid) + ":1",
        handle(old.passages, pid),
        "unknown",
    ):
        with pytest.raises(Invalid):
            lookup("row_id", v)


@pytest.mark.parametrize(
    "unknown,full,part,months",
    [
        ("a baker's dozen months", "two lakh", "two", 13),
        ("तेरह मास", "दो लाख", "दो", 13),
        ("terah maas", "do lakh", "do", 13),
    ],
)
def test_unreadable_is_model_read(unknown, full, part, months):
    text = f"FD {full}, {unknown}"
    b = Book()
    q = plan(amount=[200000, part], tenure=[period(months), unknown])
    e = b.resolve(q, text, wire=True)
    assert e.members[0] == {"amount": 200000, "tenure": Term(months, 0)}
    assert e.projection()["model_read"] == [["amount", "tenure"]]
    q["shared"]["amount"] = [199999, full]
    e = b.resolve(q, text, wire=True)
    assert e.members[0]["amount"] == 200000 and e.model_read == (("tenure",),)
    q["shared"]["amount"] = [200000, "invented span"]
    with pytest.raises(Invalid):
        b.resolve(q, text, wire=True)


@pytest.mark.parametrize(
    "term,n",
    [
        ("eighteen months", 18),
        ("सवा साल", 15),
        ("ढाई साल", 30),
        ("paune do saal", 21),
        ("dedh saal", 18),
        ("sawa saal", 15),
    ],
)
def test_normalized_wins(term, n):
    e = Book().resolve(plan(tenure=[period(n + 2), term]), term, wire=True)
    assert e.members[0]["tenure"] == Term(n, 0) and not e.model_read[0]


@pytest.mark.parametrize(
    "text",
    [
        "₹9 lakh savings, the part above ₹3 lakh",
        "₹9 लाख बचत, ₹3 लाख से ऊपर",
        "₹9 lakh savings, ₹3 lakh se upar",
    ],
)
def test_savings_threshold(text):
    q = plan("savings", "portion", amount="AMOUNT_1")
    for roles in ({}, {"AMOUNT_1": "principal", "AMOUNT_2": "threshold"}):
        e = Book().resolve(q | {"amount_roles": roles}, text, wire=True)
        assert e.members[0]["amount"] == 900000
    q["shared"]["amount"] = "AMOUNT_2"
    assert Book().resolve(q, text, wire=True).members[0]["amount"] == 900000
    with pytest.raises(Invalid):
        Book().resolve(
            plan("savings", "portion", amount="AMOUNT_1"),
            "only the part above ₹3 lakh",
            wire=True,
        )


@pytest.mark.parametrize("words", ["send by IMPS", "IMPS से भेजना", "IMPS bhejna"])
def test_examples_and_real_operands(words):
    q = plan(
        "transfer",
        "total",
        direction=["outward", words],
        channel=["imps", words],
        amount="AMOUNT_1",
        quantity=[{"identical": 2}, "twice"],
    )
    example = f"{words} ₹8,000 twice, limit ₹20,000"
    assert Book().resolve(q, example, wire=True).members[0]["amount"] == 8000
    with pytest.raises(Invalid):
        Book().resolve(q, example.replace("limit", "and"), wire=True)


@pytest.mark.parametrize(
    "lang,left,right,n",
    [
        ("en", "15 months", "15 months 1 day", 15),
        ("hi", "एक साल", "एक साल एक दिन", 12),
        ("hinglish", "ek saal", "ek saal ek din", 12),
    ],
)
@pytest.mark.parametrize("shared_span", [False, True])
def test_compound_comparison(lang, left, right, n, shared_span):
    words = left + {"en": " vs ", "hi": " और ", "hinglish": " aur "}[lang] + right
    q = plan(fact="difference") | {
        "operation": "compare",
        "alternatives": [
            {"fields": {"tenure": [period(n + 1), words if shared_span else left]}},
            {
                "fields": {
                    "tenure": [
                        {"base": period(n), "increment": period(2, "day")},
                        words if shared_span else right,
                    ]
                }
            },
        ],
    }
    b = Book()
    outcome = run(b, q, words, lang, wire=True)
    assert len(outcome.rows) == 2 and outcome.conclusion
    assert [m["tenure"] for m in b.entries["deposit_1"].members] == [
        Term(n, 0),
        Term(n, 1),
    ]
    with pytest.raises(Conflict):
        Book().resolve(plan(tenure=[period(n), words]), words, wire=True)


@pytest.mark.parametrize(
    "lang,tenure,amount",
    [
        ("en", "at thirty months", "make that twenty thousand"),
        ("hi", "तीस महीने पर", "बीस हज़ार कर दें"),
        ("hinglish", "tees mahine ke liye", "bees hazaar kar do"),
    ],
)
@pytest.mark.parametrize("product", ["fcnr", "nro", "nre"])
def test_non_domestic_survives_invented_defaults(lang, tenure, amount, product):
    book = Book()
    words = f"{product.upper()} 18 months ten thousand"
    q = plan(
        tenure=[period(18), "18 months"],
        amount=[10000, "ten thousand"],
        residency=["domestic", words],
    )
    if product == "fcnr":
        words += " USD"
        q["shared"]["currency"] = ["usd", "USD"]
    assert run(book, q, words, lang, wire=True).rows
    for k, v, text in (("tenure", period(30), tenure), ("amount", 20000, amount)):
        q = plan(**{k: [v, text], "residency": ["domestic", "not actually stated"]})
        if product == "fcnr":
            q["shared"].update(
                currency=["inr", text],
                customer_category=["regular", text],
                callable=[True, text],
            )
        result = run(book, q, text, lang, wire=True)
        assert result.rows and product.upper() in result.reply.text
        m = book.entries[f"deposit_{book.serial}"].members[0]
        assert m["residency"] == product and m["tenure"] == Term(30, 0)
        if product == "fcnr":
            assert m["currency"] == "usd"
    assert m["amount"] == 20000
    changed = run(
        book, plan(residency=["domestic", "domestic"]), "domestic", lang, wire=True
    )
    assert (
        changed.rows and book.entries["deposit_4"].members[0]["residency"] == "domestic"
    )


@pytest.mark.parametrize(
    "lang,words,offer",
    [
        ("en", "non-callable FD 37 months on 125 lakh", "specialist"),
        ("hi", "नॉन-कॉलेबल एफडी 37 महीने 125 लाख पर", "विशेषज्ञ"),
        ("hinglish", "non-callable FD 37 mahine 125 lakh pe", "specialist"),
    ],
)
def test_exclusion_never_replaces_condition(lang, words, offer):
    q = plan(
        tenure=[period(37), words], amount=[12500000, words], callable=[True, words]
    )
    b = Book()
    out = run(b, q, words, lang, wire=True)
    assert b.entries["deposit_1"].members[0]["callable"] is False
    assert not out.rows and "%" not in out.reply.text and offer in out.reply.text
    assert out.reply.citations and out.reply.text.count("?") == 1
    assert run(
        Book(),
        q,
        words.replace("non-callable", "callable").replace("नॉन-कॉलेबल", "कॉलेबल"),
        lang,
        wire=True,
    ).field
    listed = words.replace("37", "14")
    q = plan(
        tenure=[period(14), listed], amount=[12500000, listed], callable=[False, listed]
    )
    assert run(Book(), q, listed, lang, wire=True).rows


@pytest.mark.parametrize(
    "lang,question",
    [
        ("en", "How much does the debit card cost?"),
        ("hi", "डेबिट कार्ड का शुल्क क्या है?"),
        ("hinglish", "Debit card ka charge kitna hai?"),
    ],
)
@pytest.mark.parametrize(
    "bad,hint", [("F999-deadbeef", "Unknown or stale"), ("rates-6-0-6", "ambiguous")]
)
def test_exhausted_repair_is_a_question(monkeypatch, lang, question, bad, hint):
    import json

    from app.live import product_writer
    from dialogue.generation import propose
    from kb import compact
    from tests.test_cache_stream import fake

    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([["rates-6-0-6"]])
    )
    draft = json.dumps(
        {
            "parts": [
                {"type": "public", "question": question, "claims": [{"row_id": bad}]}
            ]
        }
    )
    requests = fake(monkeypatch, [draft, draft])
    model = product_writer("mock")
    try:
        (part,) = propose(model, question, lang)
    finally:
        model.close()
    assert len(requests) == 2 and hint in requests[-1][1]["messages"][-1]["content"]
    assert part.reply.kind == "clarify" and part.reply.text.count("?") == 1
    assert (
        not part.reply.queue
        and part.reply.reason != "Service unavailable"
        and "₹" not in part.reply.text
    )
    assert requests[-1][1]["model"] == "muse-ember-1.1"


def test_currency_survives_a_transfer_verb_but_never_an_identifier_label():
    from dialogue.cache_writer import public_only

    for verb in ("send", "sending", "transferring"):
        text = f"imps cost of {verb} ₹9,971 and ₹10,053"
        assert public_only(text, planning=True) == text
    for label in (
        "account ending",
        "cardending",
        "last four digits",
        "number",
        "अंतिम अंक",
        "नंबर",
        "OTP",
    ):
        assert "10,053" not in public_only(
            f"imps sending {label} ₹10,053", planning=True
        )


@pytest.mark.parametrize(
    "lang,words", [("en", "a trio"), ("hi", "तीनों"), ("hinglish", "teeno")]
)
def test_ember_uses_same_model_read_fallback(lang, words, monkeypatch):
    import json

    from app.live import product_writer
    from dialogue.call_state import CallState
    from dialogue.generation import propose
    from kb import compact
    from tests.test_cache_stream import fake

    text = f"{words} medium lockers B"
    q = plan(
        "locker",
        "total",
        size=["medium", "medium"],
        location_category=["b", "B"],
        quantity=[3, words],
    )
    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([["assets-p9"]])
    )
    requests = fake(monkeypatch, ['{"parts":[]}', json.dumps({"query": q})])
    model = product_writer("mock")
    state = CallState()
    try:
        (part,) = propose(model, text, lang, history=state)
    finally:
        model.close()
    assert "7200" in part.reply.text and requests[-1][1]["model"] == "muse-ember-1.1"
    assert state.queries.entries["locker_1"].model_read == (("quantity",),)
    assert "one to twelve parts" in requests[-1][1]["messages"][-1]["content"]


@pytest.mark.parametrize(
    "lang,yes", [("en", "yes"), ("hi", "हाँ"), ("hinglish", "haan")]
)
def test_exclusion_offers_real_simulated_choice(lang, yes, db, simulation, monkeypatch):
    import json

    from app.live import product_writer
    from control.local import LocalCall
    from control.policy import Control
    from kb import compact
    from tests.test_cache_stream import fake

    call = LocalCall(Control(db, bytes(32)), simulation[1][0]["customer_id"], lang)
    model = product_writer("mock")
    call.session.provider = model
    call.session.cascade = True
    text = "non-callable FD 37 months 125 lakh"
    q = plan(tenure=[period(37), text], amount=[12500000, text], callable=[False, text])
    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([["assets-p9"]])
    )
    requests = fake(monkeypatch, [json.dumps({"query": q})])
    try:
        view = call.step(call.cursor, "turn", text)
        assert (
            view["kind"] == "answer"
            and view["team"] == "Accounts & Deposits"
            and not call.accepted
        )
        assert "%" not in view["text"] and view["sources"]
        accepted = call.step(call.cursor, "turn", yes)
        assert (
            accepted["kind"] == "acknowledged" and call.accepted and len(requests) == 1
        )
    finally:
        call.close()
        model.close()
