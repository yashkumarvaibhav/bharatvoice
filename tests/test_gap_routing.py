"""SIMULATED end-to-end plans with deliberately collapsed writer gaps."""

from unittest.mock import patch

import pytest

from control.local import LocalCall
from dialogue.llm import Model
from kb import compact
from tests.test_binding import draft


def gap(q, team="General"):
    return {"type": "not_in_kb", "question": q, "team": team}


@pytest.fixture
def call(caller):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        yield call
    finally:
        call.close()


@pytest.mark.parametrize(
    "q",
    [
        "Vetta annual fee, my credit card limit and exact insurance delivery charges?",
        "वेटा का सालाना शुल्क, मेरे क्रेडिट कार्ड की लिमिट और बीमा की डिलीवरी का शुल्क क्या है?",
        "Vetta ka annual fee, meri credit card limit aur insurance delivery ka charge kya hai?",
    ],
)
def test_collapsed_opening(call, caller, db, q):
    with patch("dialogue.generation.completion", return_value={"parts": [gap(q)]}):
        first = call.step(call.cursor, "turn", q)
    assert first["kind"] == "verify" and "2,999" in first["text"]
    assert first["sources"] and not first["team"] and not call.accepted
    last = call.step(call.cursor, "verify", caller.entry.code)
    assert last["kind"] == "acknowledged" and last["team"] == "Investments & Insurance"
    assert last["text"].index("₹") < last["text"].index(last["team"])
    assert len(last["summary"]) == 1
    assert [i["state"] for i in last["outcomes"]] == [
        "answered",
        "answered",
        "transferred",
    ]
    assert db.execute(
        "SELECT count(*) FROM audit_event WHERE call_id=%s AND event='verification_result' AND detail='VERIFIED'",
        (call.ids["call_id"],),
    ).fetchone() == (1,)


@pytest.mark.parametrize(
    "q",
    [
        "What is the insurance delivery deadline? What is the card courier fee?",
        "बीमा की डिलीवरी का शुल्क क्या है? कार्ड की डिलीवरी का शुल्क क्या है?",
        "Insurance delivery ka charge kya hai aur card courier ka charge kya hai?",
    ],
)
def test_one_gap_two_specialists(call, q):
    with patch(
        "dialogue.generation.completion", return_value={"parts": [gap(q, "Cards")]}
    ):
        first = call.step(call.cursor, "turn", q)
    assert (
        first["kind"] == "clarify"
        and "Cards" in first["text"]
        and "Investments & Insurance" in first["text"]
    )
    assert not first["team"] and not call.accepted
    last = call.step(call.cursor, "turn", "Cards please")
    assert last["kind"] == "acknowledged" and last["team"] == "Cards"


@pytest.mark.parametrize(
    "follow,field,value",
    [
        ("and for 37 months, same deposit?", "tenure", 1125),
        ("if the amount is only 50 lakh, same offer?", "amount", 5000000),
        ("उसी जमा में 37 महीने?", "tenure", 1125),
        ("wahi FD 37 mahine ke liye?", "tenure", 1125),
    ],
)
def test_resolved_evidence_before_followup_gap(call, follow, field, value, monkeypatch):
    # This historical wire fixture exercises the explicit rollback.
    monkeypatch.setenv("BV_STRUCTURED_QUERIES", "0")
    first = "regular domestic callable FD for 15 months on 1.5 crore"
    model = call.session.provider
    model.knowledge_mode = "compact"
    model.kb_dsn = "mock"
    seen = []

    def writer(*args):
        data = args[3]
        seen.append((data["conditions"], data["compact"]))
        return {
            "parts": [draft(first, "rates-2-0-10:1") if len(seen) == 1 else gap(follow)]
        }

    with (
        patch("dialogue.generation.completion", writer),
        patch.object(
            compact, "retrieve_compact", return_value=compact.pack([["rates-2-0-10"]])
        ),
        patch.object(compact, "recover_compact", side_effect=TimeoutError),
    ):
        assert call.step(call.cursor, "turn", first)["kind"] == "answer"
        view = call.step(call.cursor, "turn", follow)
    assert (
        len(seen) == 2
        and seen[-1][0][field] == [value]
        and "rates-2-0-10" in seen[-1][1]
    )
    assert not call.accepted and not view["team"]
    assert view["kind"] == "answer" and "%" in view["text"]


def test_tier_reference_never_routes_a_paraphrased_gap_to_general(call):
    first = "Zenith annual fee"
    follow = "the plus one — what's the gift?"
    model = call.session.provider
    model.knowledge_mode = "compact"
    model.kb_dsn = "mock"
    with (
        patch(
            "dialogue.generation.completion",
            side_effect=[
                {"parts": [draft(first, "rates-5-0-5:1")]},
                {"parts": [gap("general enquiry", "Cards")]},
            ],
        ) as writer,
        patch.object(
            compact,
            "retrieve_compact",
            side_effect=[compact.pack([[pid]]) for pid in ["rates-5-0-5", "assets-p9"]],
        ),
        patch.object(compact, "recover_compact", side_effect=TimeoutError),
    ):
        call.step(call.cursor, "turn", first)
        view = call.step(call.cursor, "turn", follow)
    assert writer.call_args.args[3]["conditions"]["variants"] == ["zenithplus"]
    assert view["kind"] == "clarify" and not view["team"] and not call.accepted


def test_mixed_prose_replan_cannot_replace_the_private_part(call, caller):
    from tests.test_cache_stream import CLAIM

    public = "what is the personal loan tenure"
    private = "my credit card limit"
    missing = "what is the insurance courier deadline"
    q = f"{public}? {private}? {missing}?"
    model = call.session.provider
    model.knowledge_mode = "compact"
    model.kb_dsn = "mock"
    with (
        patch(
            "dialogue.generation.completion",
            side_effect=[
                {"parts": [gap(q)]},
                {
                    "parts": [
                        {"question": public, "type": "public", "claims": [CLAIM]},
                        {"question": private, "type": "action", "intent": "block"},
                        gap(missing),
                    ]
                },
            ],
        ) as writer,
        patch.object(
            compact, "retrieve_compact", return_value=compact.pack([["assets-p9"]])
        ),
    ):
        first = call.step(call.cursor, "turn", q)
    assert writer.call_count == 2 and private not in writer.call_args.args[3]["caller"]
    assert (
        first["kind"] == "verify"
        and CLAIM["say"] in first["text"]
        and not first["team"]
    )
    last = call.step(call.cursor, "verify", caller.entry.code)
    assert last["kind"] == "acknowledged" and last["team"] == "Investments & Insurance"
    assert "₹" in last["text"] and len(last["summary"]) == 1
