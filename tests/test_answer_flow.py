"""D-075 SIMULATED conversations through the real streaming parser and call adapter."""

import json

import pytest

from control.local import LocalCall, Stale
from dialogue.answers import approved_passages
from dialogue.cache_checks import conflicts, verify
from dialogue.cache_writer import public_only
from dialogue.generation import propose
from dialogue.grounding import Rejected
from dialogue.llm import Model
from tests.test_cache_stream import fake
from voice.early import current_claim


def claim(key, text, role="answer"):
    return {
        "passage_id": key,
        "quote": approved_passages()[key]["text"],
        "say": text,
        "role": role,
    }


def draft(question, *claims, **extra):
    return json.dumps(
        {
            "parts": [
                {
                    "question": question,
                    "type": "public",
                    "status": "answered",
                    "claims": claims,
                    **extra,
                }
            ]
        }
    )


@pytest.fixture
def call(caller):
    session = LocalCall(caller.control, caller.entry.customer_id, "en")
    session.session.provider = Model("openai")
    session.session.cascade = True
    try:
        yield session
    finally:
        session.close()


def test_probe_contract():
    from dialogue.generation import CACHE_PLAN
    from dialogue.planner import ACTIONS, READS
    from dialogue.probe import SYSTEM

    assert all(name in SYSTEM for name in (*READS, *ACTIONS))
    schema = CACHE_PLAN["properties"]
    assert set(schema) == {"parts", "reply"}
    fields = schema["parts"]["items"]["properties"]
    assert set(fields) == {
        "question",
        "status",
        "claims",
        "clarify",
        "type",
        "intent",
        "team",
        "options",
        "operation",
    }
    row, prose = fields["claims"]["items"]["anyOf"]
    assert set(row["properties"]) == {"row_id", "say"}
    assert set(prose["properties"]) == {
        "passage_id",
        "quote",
        "say",
    }


def test_followup_and_changed_age(call, monkeypatch):
    turns = [
        ("regular domestic callable fd rate for 12 months?", 9, "6.35%"),
        ("add one more day", 10, "7.10%"),
        ("the depositor is 67", 10, "7.60%"),
        ("and for 16 months?", 11, "7.50%"),
        ("instead age 45", 11, "7.00%"),
    ]
    requests = fake(
        monkeypatch, [draft(q, claim(f"rates-2-0-{n}", v)) for q, n, v in turns]
    )
    for i, (q, _, value) in enumerate(turns):
        result = call.step(call.cursor, "turn", q)
        assert value in result["text"] and "per annum" in result["text"]
        messages = requests[i][1]["messages"]
        assert len(messages) == 2 * i + 3 and messages[-1] == {
            "role": "user",
            "content": q,
        }


def test_senior_binding_is_atomic(call, monkeypatch):
    q = "the depositor is 60, what is the fd rate for 14 months?"
    context = claim("rates-2-0-2", "The slab is Less than 3 Crore.")
    wrong = claim("rates-2-0-10", "The rate is 7.10%.")
    wrong["row_id"] = "rates-2-0-10:1"
    requests = fake(
        monkeypatch,
        [draft(q, context, wrong)],
    )
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    try:
        view = call.step(call.cursor, "turn", q)
    finally:
        current_claim.reset(token)
    assert len(requests) == 1 and heard == [view["text"]]
    assert "7.10%" not in str(heard) + view["text"]
    assert "below 3 crore" in view["text"] and "Effective" not in view["text"]
    assert "7.60%" in view["text"] and "senior" in view["text"]
    assert "Would you" not in view["text"]
    assert view["kind"] == "answer"
    assert call.session.provider.samples[-1]["outcomes"] == ["corrected_from_row"]


def test_queued_current_cursor_accepts_questions(call, monkeypatch):
    q = "is delivery tracking available for cards?"
    from tests.test_cache_stream import QUESTION, VALID

    requests = fake(monkeypatch, [draft(q, status="not_in_kb"), VALID, VALID])
    old = call.cursor
    view = call.step(old, "turn", q)

    assert view["kind"] == "acknowledged" and "ended" not in view["text"]
    with pytest.raises(Stale):
        call.step(old, "turn", q)
    assert call.step(call.cursor, "turn", QUESTION)["sources"]
    assert call.speech(call.cursor, QUESTION)["sources"]
    assert len(requests) == 3


@pytest.mark.parametrize(
    "lang,q",
    [
        (
            "en",
            "compare altura and vetta annual fees",
        ),
        ("hi", "Altura और Vetta की सालाना फीस कितनी है?"),
        (
            "hinglish",
            "altura aur vetta ki fees kya hai?",
        ),
    ],
)
def test_two_products_and_missing_side(lang, q, monkeypatch):
    q = q.casefold()
    a = claim("rates-5-0-2", "Altura ₹199.")
    b = claim("rates-5-0-4", "Vetta ₹2,999.")
    fake(monkeypatch, [draft(q, a, b), draft(q, a, status="not_in_kb")])
    (good,) = propose(Model("openai"), q, lang)
    assert (
        all(
            v in good.reply.text for v in ("Altura", "Vetta", "₹199", "₹2,999", "₹2800")
        )
        and len(good.reply.citations) == 2
    )
    partial, gap = propose(Model("openai"), q, lang)
    assert "₹199" in partial.reply.text and gap.reply.queue == "Cards"


def test_distinct_cases_keep_direction():
    p = approved_passages()["rates-7-0-5"]
    rows = []
    for quote in ("Up to 1 Lakh : ₹ 2/ transaction", "Above 1 Lakh: ₹ 10/ transaction"):
        verify("outward neft fee", p, quote, quote)
        with pytest.raises(Rejected):
            verify("inward neft fee", p, quote, quote)
        rows.append((p, quote, quote))
    assert not conflicts("outward neft fees", rows)
    p = approved_passages()["rates-7-0-9"]
    rows = [
        (p, p["text"], t) for t in ("First inward fee ₹500.", "Second inward fee ₹550.")
    ]
    assert not conflicts("first vs second inward return fee", rows)
    with pytest.raises(Rejected):
        verify("outward fee", p, p["text"], "₹550")


def test_option_labels_and_fragment(monkeypatch):
    q = "emi conversion fee?"
    other = "personal loan tenure?"
    fake(
        monkeypatch,
        [
            draft(q, status="clarify", clarify="Xpress EMI ya Instant EMI?"),
            draft(
                other,
                claim("assets-p9", "Personal loan tenure is 12 months to 60 months."),
                claim("assets-p9", "or a group fixed deposit."),
            ),
        ],
    )
    assert (
        propose(Model("openai"), q, "hinglish")[0].reply.text
        == "Xpress EMI ya Instant EMI?"
    )
    reply = propose(Model("openai"), other, "en")[0].reply
    assert "60 months" in reply.text and "group" in reply.text


@pytest.mark.parametrize(
    "q",
    [
        "required balance for kisan savings?",
        "minimum balance for my savings account?",
        "my daughter's eligibility for savings?",
        "mera card annual fee kya hai?",
        "मेरे खाते का न्यूनतम बैलेंस क्या है?",
    ],
)
def test_public_terms_stay_public(q):
    assert public_only(q) == q
    assert public_only("my actual balance?") == ""


@pytest.mark.parametrize(
    "lang,q,private,speech,no,yes",
    [
        (
            "en",
            "personal loan tenure?",
            "my emi",
            "The term is 12 to 60 months.",
            "no",
            "yes",
        ),
        (
            "hi",
            "लोन की अवधि कितनी है?",
            "मेरी ईएमआई कितनी है",
            "अवधि 12 से 60 महीने है।",
            "नहीं",
            "हाँ",
        ),
        (
            "hinglish",
            "loan tenure kitna hai?",
            "meri emi",
            "Tenure 12 se 60 months hai.",
            "nahi",
            "haan",
        ),
    ],
)
def test_mixed_verify_read_and_direct_transfer(
    call, caller, monkeypatch, lang, q, private, speech, no, yes
):
    call.session.language = lang
    good = claim("assets-p9", speech)
    gap = draft(q, status="not_in_kb")
    read = {"question": private, "type": "personal", "intent": "loan.emi_amount"}
    mixed_draft = json.loads(draft(q, good, good))
    mixed_draft["parts"].append(read)
    requests = fake(
        monkeypatch, [json.dumps(mixed_draft), json.dumps({"parts": [read]}), gap]
    )

    def step(text):
        result = call.step(call.cursor, "turn", text)
        assert result["text"]
        return result

    mixed = step(q + " " + private + "?")
    assert (
        mixed["kind"] == "verify"
        and mixed["text"].startswith(speech)
        and mixed["text"].count(speech) == 1
    )
    assert private in str(requests[-1][1]["messages"][1:])
    assert call.step(call.cursor, "verify", caller.entry.code)["kind"] == "read"
    assert step(private)["kind"] == "read"
    end = step(q)
    assert end["kind"] == "acknowledged" and end["summary"] and len(requests) == 3


def test_independent_quote_and_number_checks(monkeypatch):
    q = "personal loan tenure?"
    good = claim("assets-p9", "It runs up to 60 months.")
    quote = good | {"quote": good["quote"].swapcase()}
    number = good | {"say": "It runs up to 61 months."}
    requests = fake(monkeypatch, [draft(q, quote, number, good)])
    model = Model("openai")
    answer, pending = propose(model, q, "en")
    assert pending.reply.kind == "clarify" and not pending.reply.queue
    assert answer.reply.text == good["say"] and len(requests) == 1
    assert model.samples[-1]["rejections"] == ["quote", "number"]


def test_wrong_fee_corrected_from_allowed_rows(call, monkeypatch):
    q = "how much is the neft outward charge for ₹10 thousand?"
    requests = fake(
        monkeypatch,
        [draft(q, {"row_id": "rates-7-0-5:3"})],
    )
    view = call.step(call.cursor, "turn", q)
    assert "₹ 2 per transaction" in view["text"] and "Outward" in view["text"]
    assert "[rates-7-0-5]" in requests[0][1]["messages"][0]["content"]
    assert len(requests) == 1 and call.session.provider.samples[-1]["mismatches"] == 1


def test_multiple_protected_parts_share_verification(call, caller, monkeypatch):
    requests = fake(
        monkeypatch,
        [
            json.dumps(
                {
                    "parts": [
                        {"type": "personal", "question": q, "intent": name}
                        for q, name in [
                            ("my emi", "loan.emi_amount"),
                            ("my fd balance", "fd.balance"),
                        ]
                    ]
                }
            )
        ],
    )
    first = call.step(call.cursor, "turn", "My EMI and my FD balance?")
    assert (
        first["kind"] == "verify" and "EMI" in first["text"] and "FD" in first["text"]
    )
    read = call.step(call.cursor, "verify", caller.entry.code)
    assert read["text"].count("₹") == 2 and not requests
    assert read["protected_speech"]
    assert read["text"].index("EMI") < read["text"].index("fixed deposit balance")


def test_action_waits_for_keypad_and_confirmation(call, caller, monkeypatch):
    q = "personal loan tenure?"
    plan = json.loads(draft(q, claim("assets-p9", "The tenure is 12 to 60 months.")))
    plan["parts"].append(
        {
            "question": "temporarily block my debit card",
            "type": "action",
            "intent": "temporary_block",
        }
    )
    requests = fake(monkeypatch, [json.dumps(plan)])
    first = call.step(call.cursor, "turn", q + " Temporarily block my debit card.")
    assert first["kind"] == "verify" and first["text"].startswith("The tenure")
    assert "block" in requests[0][1]["messages"][-1]["content"]
    assert call.step(call.cursor, "verify", caller.entry.code)["kind"] == "confirm"
    assert call.step(call.cursor, "cancel")["kind"] == "cancelled" and not call.accepted


@pytest.mark.parametrize(
    "fragment",
    [
        "and for eighty thousand?",
        "same amount but the other way",
        "both for the plus variant",
        "किन श्रेणियों में मुफ्त है?",
        "अड़तीस महीने कर दें तो?",
    ],
)
def test_public_followup_cannot_close(call, monkeypatch, fragment):
    first = "What is the personal loan term?"
    good = claim("assets-p9", "It runs for 12 to 60 months.")
    requests = fake(
        monkeypatch,
        [
            draft(first, good),
            draft(fragment, status="not_in_kb", team="General"),
            draft(first, good),
        ],
    )
    assert call.step(call.cursor, "turn", first)["kind"] == "answer"
    view = call.step(call.cursor, "turn", fragment)
    assert (
        view["kind"] == "clarify" and not view["team"] and view["text"].count("?") == 1
    )
    assert requests[1][1]["messages"][-2]["content"] == good["say"]
    assert call.step(call.cursor, "turn", first)["kind"] == "answer"


def test_read_omitted_from_mixed_turn(call, caller, monkeypatch):
    fake(monkeypatch, [draft("dispute deadline", status="not_in_kb", team="General")])
    first = call.step(
        call.cursor,
        "turn",
        "Please check my card payment due date, and tell me the dispute deadline.",
    )
    assert first["kind"] == "verify" and not first["team"]
    last = call.step(call.cursor, "verify", caller.entry.code)
    assert last["kind"] == "acknowledged" and last["team"] == "Disputes"
    assert last["text"].index("due date on your credit card") < last["text"].index(
        "Disputes"
    )


@pytest.mark.parametrize(
    "q",
    [
        "What is the RD penalty per ₹100?",
        "Cheque return charges?",
        "Can my son get a Kids account card?",
    ],
)
def test_general_policy_cannot_become_read(call, monkeypatch, q):
    requests = fake(monkeypatch, [draft(q, type="personal", intent="card.outstanding")])
    view = call.step(call.cursor, "turn", q)
    assert (
        len(requests) == 1 and view["kind"] == "clarify" and not call.plan.pending_reads
    )


def test_explicit_dispute_request(call):
    result = call.step(
        call.cursor,
        "turn",
        "Please get me someone about challenging an international charge.",
    )
    assert result["kind"] == "acknowledged" and result["team"] == "Disputes"
