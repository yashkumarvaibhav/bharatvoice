"""SIMULATED hostile gap proposals. No network or model-supplied private values."""

from unittest.mock import patch

import pytest

from control.capabilities import capability
from control.local import LocalCall
from dialogue.llm import Model
from dialogue.planner import READS
from dialogue.routing import resolve_team
from dialogue.teams import ACCOUNTS


@pytest.fixture
def gap_call(caller):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True

    def gap(model, stage, instruction, data, *args):
        return {
            "parts": [
                {"question": data["caller"], "type": "not_in_kb", "team": "Cards"}
            ]
        }

    with patch("dialogue.generation.completion", gap):
        yield call
    call.close()


def verify_once(call, db):
    assert db.execute(
        "SELECT count(*) FROM audit_event WHERE call_id=%s AND event='verification_result' AND detail='VERIFIED'",
        (call.ids["call_id"],),
    ).fetchone() == (1,)
    assert not db.execute(
        "SELECT 1 FROM transfer WHERE call_id=%s", (call.ids["call_id"],)
    ).fetchone()
    assert not db.execute("SELECT 1 FROM card_write").fetchone()


@pytest.mark.parametrize(
    "lang,start,debit,change,kind",
    [
        (
            "en",
            "Read my primary savings balance",
            "Which debit was last on it?",
            "Actually the second account instead",
            "Which type is that account?",
        ),
        (
            "hi",
            "मेरे मुख्य बचत खाते में कितने पैसे हैं?",
            "उसी खाते से आखिरी कटौती कितनी थी?",
            "दूसरे खाते का देखिए",
            "वह किस प्रकार का खाता है?",
        ),
        (
            "hinglish",
            "Mera primary account balance batao",
            "Usi khate ka last debit batao",
            "Actually doosra account",
            "Usi account ka type kya hai?",
        ),
    ],
)
def test_verified_account_reference_and_correction(
    gap_call, caller, db, lang, start, debit, change, kind
):
    call = gap_call
    call.session.language = lang

    def ask(q):
        return call.step(call.cursor, "turn", q)

    assert ask(start)["kind"] == "verify"
    assert call.step(call.cursor, "verify", caller.entry.code)["kind"] == "read"
    for q, field, slot in [
        (debit, "last_debit", 1),
        (change, "last_debit", 2),
        (kind, "account_type", 2),
    ]:
        result = ask(q)
        assert result["kind"] == "read" and not result["team"]
        assert (
            call.session.active.intent == field
            and call.session.active.entities.slot == slot
        )
    verify_once(call, db)


@pytest.mark.parametrize(
    "lang,action,follow",
    [
        (
            "en",
            "Temporarily freeze my debit card",
            "Does that card work for online purchases?",
        ),
        ("hi", "मेरा डेबिट कार्ड बंद कर दीजिए", "इससे एटीएम में निकासी चालू है क्या?"),
        (
            "hinglish",
            "Mera debit card block kar do",
            "Ab usi card se shop pe swipe chalega?",
        ),
    ],
)
def test_cancel_does_not_erase_the_card_or_repeat_action(
    gap_call, caller, db, lang, action, follow
):
    call = gap_call
    call.session.language = lang
    assert call.step(call.cursor, "turn", action)["kind"] == "verify"
    assert call.step(call.cursor, "verify", caller.entry.code)["kind"] == "confirm"
    assert call.step(call.cursor, "cancel")["kind"] == "cancelled"
    result = call.step(call.cursor, "turn", follow)
    channel = {"en": "ECOM", "hi": "ATM", "hinglish": "POS"}[lang]
    assert result["kind"] == "read" and channel in result["text"]
    assert not any(x in result["text"] for x in {"ATM", "ECOM", "POS"} - {channel})
    assert call.session.active.intent == "switches" and not call.binding
    verify_once(call, db)


@pytest.mark.parametrize(
    "q", ["That card?", "उस पर क्या?", "Woh wala?", "The latest one?"]
)
def test_unresolved_reference_is_one_question(gap_call, q):
    view = gap_call.step(gap_call.cursor, "turn", q)
    assert view["kind"] == "clarify" and view["text"].count("?") == 1
    assert not gap_call.accepted


def test_selected_account_survives_label_prompt(gap_call, caller, db):
    call = gap_call
    assert (
        call.step(call.cursor, "turn", "My savings account balance")["kind"] == "verify"
    )
    assert call.step(call.cursor, "verify", caller.entry.code)["kind"] == "clarify"
    assert call.step(call.cursor, "turn", "The second one")["kind"] == "read"
    label = call.session.active.entities.last4
    for q in ["Latest transaction on that account?", "The latest one?"]:
        assert call.step(call.cursor, "turn", q)["kind"] == "read"
        assert call.session.active.intent == "transactions"
        assert call.session.active.entities.last4 == label and label not in str(
            call.session.public_history
        )
    verify_once(call, db)


def test_all_closed_reads_recoverable():
    prompts = {
        "balance": "My primary account balance",
        "account_type": "My savings account type",
        "last_debit": "Latest debit in my savings account",
        "transactions": "My last account transaction",
        "debit_status": "Is my debit card blocked?",
        "switches": "Is POS enabled on my debit card?",
        "fd_maturity": "मेरी एफडी कब पूरी होगी?",
        "fd_summary": "Meri FD ka balance",
        "fd_rate": "What is the rate on my FD?",
        "cc_payment": "My credit card outstanding",
        "cc_available": "What is my credit card limit?",
        "statement": "What is my credit card bill date?",
        "due_first": "When is my credit card payment due?",
        "loan_outstanding": "My loan outstanding",
        "emi_counts": "How many EMIs have I paid?",
        "emi_due": "Meri EMI kitni hai?",
    }
    assert set(prompts) == set(READS.values())
    for field, q in prompts.items():
        assert capability(q.casefold()) == field, q


@pytest.mark.parametrize(
    "q",
    [
        "My account debit reversal timeline",
        "Usi khate ka debit certificate",
        "उस खाते की कटौती का विवरण",
    ],
)
def test_team_ignores_model_and_stale_card_context(q):
    assert (
        resolve_team(q.casefold(), [("my debit card", "")], "Cards", holding="debit")
        == ACCOUNTS
    )


def test_recovered_action_requires_confirmation(gap_call, caller, db):
    call = gap_call
    assert (
        call.step(call.cursor, "turn", "Disable online payments on my debit card")[
            "kind"
        ]
        == "verify"
    )
    assert call.step(call.cursor, "verify", caller.entry.code)["kind"] == "confirm"
    assert call.binding.action == "disable_ecom"
    verify_once(call, db)
    assert call.step(call.cursor, "cancel")["kind"] == "cancelled"


@pytest.mark.parametrize(
    "request_text,field",
    [
        ("Turn ATM off on my debit card", "disable_atm"),
        ("मेरे डेबिट कार्ड पर ऑनलाइन चालू कर दो", "enable_ecom"),
        ("Mere debit card par POS band kar do", "disable_pos"),
        ("Please unblock my debit card", "unblock"),
        ("Check the block status of my debit card", "debit_status"),
        ("My most recent debit", "last_debit"),
        ("When will my EMI be due?", "emi_due"),
    ],
)
def test_explicit_operation(request_text, field):
    assert capability(request_text.casefold()) == field


@pytest.mark.parametrize(
    "q",
    [
        "What is the annual fee of my debit card?",
        "How do I block my debit card?",
        "My account debit limit?",
        "My brother's debit card status?",
        "Does my FD have a nominee?",
        "Why was the ATM payment declined?",
    ],
)
def test_no_substitution(q):
    assert capability(q.casefold(), "debit") is None


def test_unsupported_only_after_verified_read(gap_call, caller, db):
    call = gap_call
    parts = [
        {"type": "not_in_kb", "team": "Cards", "question": q}
        for q in ("my main savings balance", "my account debit reversal timeline")
    ]
    with patch("dialogue.generation.completion", return_value={"parts": parts}):
        first = call.step(
            call.cursor,
            "turn",
            "My main savings balance and my account debit reversal timeline?",
        )
    assert first["kind"] == "verify" and not first["team"]
    assert not db.execute(
        "SELECT 1 FROM transfer WHERE call_id=%s", (call.ids["call_id"],)
    ).fetchone()
    final = call.step(call.cursor, "verify", caller.entry.code)
    assert final["kind"] == "acknowledged" and final["team"] == ACCOUNTS
    assert [x["state"] for x in final["outcomes"]] == ["answered", "transferred"]
    assert final["text"].index("₹") < final["text"].index(ACCOUNTS)


def test_caller_controls_operation_and_target(gap_call, caller, db):
    call = gap_call
    with patch(
        "dialogue.generation.completion",
        return_value={
            "parts": [
                {
                    "type": "not_in_kb",
                    "team": "Cards",
                    "question": "block my debit card",
                }
            ]
        },
    ):
        view = call.step(
            call.cursor, "turn", "Show my secondary savings account balance"
        )
    assert view["kind"] == "verify"
    assert call.step(call.cursor, "verify", caller.entry.code)["kind"] == "read"
    assert call.session.active.intent == "balance" and call.plan.slot == 2
    verify_once(call, db)
