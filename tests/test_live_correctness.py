"""Exercise the actual SIMULATED app entrypoint, provider wire and policy. Offline."""

import json
from time import monotonic
from unittest.mock import patch

import httpx
import pytest

from app.live import open_call
from control.policy import lookup_key
from dialogue import cache_writer
from dialogue.grounding import Rejected
from dialogue.probe import COMPACT_SYSTEM
from kb import compact
from scripts.callers import mobile_for
from tests.test_binding import draft, raw
from tests.test_cache_stream import QUESTION, VALID, fake
from tests.test_inherit import LANGS, SCRIPTS
from voice.early import current_claim


@pytest.fixture
def live(simulation, monkeypatch, db):
    monkeypatch.setenv("DATABASE_URL", simulation[0])
    monkeypatch.setenv("SPEECH", "openai")
    monkeypatch.delenv("DIALOGUE", raising=False)
    monkeypatch.delenv("BV_KB_DSN", raising=False)
    call = open_call(bytes(32), lookup_key(mobile_for(db, simulation[1][0])))
    try:
        assert call.session.provider.kb_dsn == simulation[0]
        assert call.session.provider.knowledge_mode == "compact"
        with patch.object(
            compact, "retrieve_compact", return_value=compact.pack([["assets-p9"]])
        ):
            yield call
    finally:
        call.session.provider.close()
        call.close()
        call.control.conn.close()


@pytest.mark.parametrize(
    "failure,reason",
    [
        (None, None),
        (429, "provider_unavailable"),
        (httpx.ReadTimeout("timeout"), "timeout"),
        ("{", "invalid_response"),
    ],
)
def test_real_default_and_fallback(live, monkeypatch, failure, reason):
    requests = fake(monkeypatch, [failure, VALID] if failure else [VALID])
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    try:
        view = live.step(live.cursor, "turn", QUESTION)
    finally:
        current_claim.reset(token)
    assert view["kind"] == "answer" and heard == [view["text"]]
    assert len(requests) == 1 + int(bool(failure))
    first = requests[0][1]
    assert first["model"] == "gpt-6-luna" and first["reasoning_effort"] == "low"
    assert (
        first["messages"][0]["content"] == COMPACT_SYSTEM
        and first["prompt_cache_retention"] == "24h"
    )
    last = requests[-1][1]
    if failure:
        assert (
            last["model"] == "muse-ember-1.1" and last["messages"] == first["messages"]
        )
        assert "prompt_cache_retention" not in last
    diag = live.session.provider.samples[-1]
    assert (
        diag["answered_by"]["model"] == last["model"]
        and diag["fallback_reason"] == reason
    )


def test_published_or_expired_cannot_retry(live, monkeypatch):
    class Progress:
        published = False

    progress = Progress()

    def fail(*args):
        progress.published = True
        raise TimeoutError

    fake(monkeypatch, [])
    with patch.object(cache_writer, "receive", side_effect=fail) as wire:
        data = {
            "caller": QUESTION,
            "reply_language": "English",
            "compact": "test",
            "progress": progress,
        }
        with pytest.raises(Rejected):
            cache_writer.answer(live.session.provider, COMPACT_SYSTEM, data, 100)
        assert wire.call_count == 1
        progress.published = False
        with pytest.raises(Rejected):
            cache_writer.answer(
                live.session.provider,
                COMPACT_SYSTEM,
                data | {"deadline": monotonic() - 1},
                100,
            )
        assert wire.call_count == 1


def test_missing_public_fact_only(live, monkeypatch):
    q = "What is the minimum balance for Swadesh savings?"
    gap = raw({"type": "not_in_kb", "team": "Accounts & Deposits", "question": q})
    requests = fake(monkeypatch, [gap, raw(draft(q, "rates-1-1-12:1"))])
    with patch.object(
        compact, "recover_compact", return_value=compact.pack([["rates-1-1-12"]])
    ) as recovery:
        view = live.step(live.cursor, "turn", q)
    recovery.assert_called_once()
    assert "swadesh" in recovery.call_args.args[1]
    assert len(requests) == 2 and all(r["model"] == "gpt-6-luna" for _, r in requests)
    assert view["kind"] == "answer" and "5,000 AMB" in view["text"]


@pytest.mark.parametrize(
    "q,rid,required",
    [
        ("IMPS outward two thousand", "rates-7-0-6:3", "₹ 2.5"),
        ("Compare RTGS sender and recipient fees", "rates-7-0-7:1", "₹ 10"),
        ("Total for two physical duplicate statements", "rates-5-0-37:1", "₹200"),
    ],
)
def test_local_repair_no_second_model(live, monkeypatch, q, rid, required):
    # Historical IDs are supported only in rollback mode.
    monkeypatch.setenv("BV_STRUCTURED_QUERIES", "0")
    requests = fake(monkeypatch, [raw(draft(q, rid))])
    with patch.object(compact, "recover_compact", side_effect=AssertionError):
        view = live.step(live.cursor, "turn", q)
    assert required in view["text"] and len(requests) == 1


def test_human_bypasses_writer(live, monkeypatch):
    requests = fake(monkeypatch, [])
    view = live.step(live.cursor, "turn", "I want a human agent for my loan")
    assert not requests and view["kind"] == "acknowledged" and view["team"] == "Loans"


def test_unsupported_after_evidence(live, monkeypatch):
    q = "Can you guarantee the loan tenure?"
    gap = json.dumps({"parts": [{"type": "not_in_kb", "team": "Loans", "question": q}]})
    requests = fake(monkeypatch, [gap, gap])
    with patch.object(
        compact, "recover_compact", return_value=compact.pack([["assets-p14"]])
    ):
        view = live.step(live.cursor, "turn", q)
    assert (
        1 <= len(requests) <= 2
        and view["kind"] == "acknowledged"
        and view["team"] == "Loans"
    )


def test_empty_evidence_does_not_transfer(live, monkeypatch):
    requests = fake(monkeypatch, [])
    with patch.object(compact, "retrieve_compact", return_value=("", [])):
        view = live.step(live.cursor, "turn", QUESTION)
    assert not requests and view["kind"] == "clarify" and not view["team"]


def test_query_vector_only_for_recovery(live):
    from contextlib import nullcontext
    from unittest.mock import MagicMock

    import numpy as np

    vector = np.ones(512)
    db = MagicMock()
    with (
        patch("dialogue.cache_writer.client_for", return_value=nullcontext(object())),
        patch("kb.hybrid.embed", return_value=[vector]) as embed,
        patch("kb.compact.psycopg.connect", return_value=nullcontext(db)),
        patch("kb.compact.check_index"),
        patch("kb.compact.rank", return_value=["assets-p9", "assets-p14"]) as rank,
    ):
        _, ids = compact.recover_compact(
            live.session.provider,
            "personal loan tenure",
            ["assets-p14"],
            monotonic() + 5,
        )
        assert "assets-p9" in ids and rank.call_args.args[2] is vector
        embed.assert_called_once()


def test_failed_retrieval_cannot_schedule_handoff(live, monkeypatch):
    q = "Minimum balance for Swadesh savings?"
    gap = raw({"type": "not_in_kb", "question": q, "team": "Accounts & Deposits"})
    requests = fake(monkeypatch, [gap])
    with patch.object(compact, "recover_compact", side_effect=TimeoutError):
        view = live.step(live.cursor, "turn", q)
    assert view["kind"] == "clarify" and not view["team"] and len(requests) == 1


def test_query_only_live_wire(live, monkeypatch):
    q = "Compare a medium locker in category B and a large one in the same category"
    query = {
        "operation": "compare",
        "family": "locker",
        "fact": "difference",
        "shared": {"location_category": ["b", "B"]},
        "alternatives": [{"fields": {"size": [s, s]}} for s in ["medium", "large"]],
    }
    second = {
        "operation": "revise",
        "family": "locker",
        "fact": "rent",
        "ref": "locker_1.2",
        "retain": ["size"],
        "shared": {"location_category": ["c", "C"]},
    }
    follow = "The second in C?"
    requests = fake(
        monkeypatch,
        [
            429,
            raw({"type": "public", "question": q, "query": query}),
            raw({"type": "public", "question": follow, "query": second}),
        ],
    )
    heard = []
    marker = current_claim.set(lambda text, *_: heard.append(text))
    try:
        with (
            patch("dialogue.call_state.update", side_effect=AssertionError),
            patch("dialogue.probe.update", side_effect=AssertionError),
            patch("dialogue.bound.bind", side_effect=AssertionError),
        ):
            first = live.step(live.cursor, "turn", q)
            last = live.step(live.cursor, "turn", follow)
    finally:
        current_claim.reset(marker)
    assert heard == [first["text"], last["text"]]
    assert all(
        x in first["text"]
        for x in [
            "Medium",
            "Large",
            "category B",
            "₹2400",
            "₹5000",
            "₹2600",
            "annual rent",
        ]
    )
    assert "category C" in last["text"] and "₹4000" in last["text"]
    assert len(requests) == 3 and requests[1][1]["model"] == "muse-ember-1.1"
    assert "locker_1" in str(
        requests[2]
    ) and "Ordered alternatives and confirmed conditions" not in str(requests[2])
    assert {s["id"] for s in last["sources"]} == {"rates-4-1-9", "rates-4-1-5"}


def test_legacy_cell_cannot_supply_structured_price(live, monkeypatch):
    q = "IMPS outward two thousand"
    fake(monkeypatch, [raw(draft(q, "rates-7-0-6:3"))])
    with patch("dialogue.call_state.update", side_effect=AssertionError):
        view = live.step(live.cursor, "turn", q)
    assert view["kind"] == "clarify" and "₹" not in view["text"]


def test_query_single_slab_then_unavailable(live, monkeypatch):
    q = "Regular callable NRE FD for sixteen months"
    first = {
        "operation": "new",
        "family": "deposit",
        "fact": "rate",
        "shared": {
            "residency": ["nre", "NRE"],
            "tenure": [{"unit": "month", "value": 16}, "sixteen months"],
            "customer_category": ["regular", "regular"],
            "callable": [True, "callable"],
            "amount": "uncertain",
        },
    }
    second = {
        "operation": "revise",
        "family": "deposit",
        "fact": "availability",
        "ref": "deposit_1",
        "retain": ["*"],
        "shared": {"amount": [40000000, "four crore"]},
    }
    fake(
        monkeypatch,
        [
            raw({"type": "public", "question": caller, "query": obj})
            for caller, obj in [(q, first), ("four crore", second)]
        ],
    )
    start = live.step(live.cursor, "turn", q)
    assert (
        start["kind"] == "answer"
        and "7.00%" in start["text"]
        and "below 3 crore" in start["text"]
    )
    view = live.step(live.cursor, "turn", "four crore")
    assert (
        "no matching offer" in view["text"]
        and "%" not in view["text"]
        and view["sources"]
    )


@pytest.mark.parametrize(
    "bad",
    [
        "",
        '{"parts":[]}',
        '{"query":{"family":"deposit"}}',
        '{"query":{"family":"deposit","operation":"new","fact":"rate","shared":{"tenure":[{"unit":"nonsense","value":4},"four months"]}}}',
    ],
)
def test_bad_structured_response_uses_one_clean_fallback(live, monkeypatch, bad):
    q = "FD for four months"
    good = json.dumps(
        {
            "query": {
                "family": "deposit",
                "operation": "new",
                "fact": "rate",
                "shared": {"tenure": [{"unit": "months", "value": 4}, "four months"]},
            }
        }
    )
    requests = fake(monkeypatch, [bad, good])
    view = live.step(live.cursor, "turn", q)
    assert view["kind"] == "answer" and "5.25%" in view["text"]
    assert [r["model"] for _, r in requests] == ["gpt-6-luna", "muse-ember-1.1"]
    assert live.session.public_history.queries.serial == 1
    assert live.session.provider.samples[-1]["fallback_reason"] in {
        "invalid_response",
        "invalid_query",
    }


def test_timeout_leaves_room_for_fallback_and_never_reasks(live, monkeypatch):
    monkeypatch.setenv("BV_HEDGE_SECONDS", "0")
    monkeypatch.setenv("META_MODEL_API_KEY", "mock")
    deadlines = []

    def send(model, provider, url, request, deadline, progress):
        deadlines.append(deadline)
        if provider == "openai":
            raise TimeoutError
        return VALID, {}

    with (
        patch.object(cache_writer, "receive", send),
        patch.object(cache_writer.budget, "reserve", return_value=1),
    ):
        start = monotonic()
        view = live.step(live.cursor, "turn", QUESTION)
    assert view["kind"] == "answer" and len(deadlines) == 2
    assert deadlines[1] - deadlines[0] > 2 and deadlines[1] - start <= 8.1


def test_exhausted_invalid_preserves_one_concrete_question(live, monkeypatch):
    q = "A locker in category C"
    bad = json.dumps(
        {
            "query": {
                "family": "locker",
                "operation": "new",
                "fact": "rent",
                "shared": {"location_category": ["c", "C"], "size": ["huge", "locker"]},
            }
        }
    )
    requests = fake(monkeypatch, [bad, bad])
    view = live.step(live.cursor, "turn", q)
    assert view["kind"] == "clarify" and view["text"].count("?") == 1
    assert (
        "small" in view["text"]
        and "extra large" in view["text"]
        and "₹" not in view["text"]
    )
    assert len(requests) == 2 and live.session.public_history.queries.serial == 0


def test_inconsistent_category_is_not_a_transport_failure(live, monkeypatch):
    q = "General public rate on a domestic FD, age 74"
    bad = json.dumps(
        {
            "query": {
                "family": "deposit",
                "operation": "new",
                "fact": "rate",
                "shared": {
                    "customer_category": ["regular", "General public rate"],
                    "age": [74, "74"],
                },
            }
        }
    )
    requests = fake(monkeypatch, [bad])
    view = live.step(live.cursor, "turn", q)
    assert len(requests) == 1 and view["kind"] == "clarify"
    assert (
        "regular" in view["text"]
        and "senior" in view["text"]
        and "%" not in view["text"]
    )


def test_unconfirmed_repeat_never_streams_one_amount_twice(live, monkeypatch):
    q = "Send ten thousand and then ten thousand and one by IMPS. Total fee?"
    common = {"channel": ["imps", "IMPS"], "direction": ["outward", "Send"]}
    obj = {
        "family": "transfer",
        "fact": "total",
        "operation": "new",
        "shared": common | {"amount": [10000, "ten thousand"], "quantity": [2, q]},
    }
    bad = raw({"type": "public", "question": q, "query": obj})
    correct = obj | {
        "operation": "compare",
        "shared": common,
        "alternatives": [
            {"fields": {"amount": [10000, "ten thousand"]}},
            {"fields": {"amount": [10001, "ten thousand and one"]}},
        ],
    }
    good = raw({"type": "public", "question": q, "query": correct})
    requests = fake(monkeypatch, [bad, good])
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    try:
        view = live.step(live.cursor, "turn", q)
    finally:
        current_claim.reset(token)
    assert len(requests) == 2 and heard == [view["text"]]
    assert "₹7.5" in view["text"] and "₹10,001" in view["text"]
    assert live.session.public_history.queries.serial == 1


@pytest.mark.parametrize("mode", ["portion", "total", "legacy", "quote"])
def test_savings_on_live_path(live, monkeypatch, mode):
    q = "What interest applies on the upper portion of seven lakh in NRE savings?"
    obj = {
        "family": "savings",
        "fact": mode,
        "operation": "new",
        "shared": {"amount": [700000, "seven lakh"], "residency": ["nre", "NRE"]},
    }
    part = {"type": "public", "question": q, "query": obj}
    if mode == "legacy":
        part = draft(q, "rates-1-2-2:6")
    if mode == "quote":
        part = {
            "question": q,
            "claims": [
                {
                    "passage_id": "rates-1-2-2",
                    "quote": "3.50% p.a.",
                    "say": "The rate is 3.50% p.a.",
                }
            ],
        }
    fake(monkeypatch, [raw(part)])
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    try:
        view = live.step(live.cursor, "turn", q)
    finally:
        current_claim.reset(token)
    if mode == "portion":
        assert heard == [view["text"]] and len(view["sources"]) == 1
        assert "₹200,000" in view["text"] and view["text"].count("%") == 4
    else:
        assert (
            not heard
            and "%" not in view["text"]
            and view["team"] == "Accounts & Deposits"
        )
        assert view["kind"] == "clarify"


@pytest.mark.parametrize("script", SCRIPTS)
@pytest.mark.parametrize("lang", LANGS)
def test_implicit_revision_on_product_wire(live, monkeypatch, script, lang):
    """Run the short follow-up as a fresh planner proposal through Control."""
    family, fact, base, start, change, follow, spoken = script
    live.session.language = lang
    i = LANGS.index(lang)

    def proposal(words, values):
        shared = {
            k: [{"identical": v} if k == "quantity" else v, words]
            for k, v in values.items()
        }
        return raw(
            {
                "type": "public",
                "question": words,
                "query": {
                    "family": family,
                    "fact": fact,
                    "operation": "new",
                    "shared": shared,
                },
            }
        )

    requests = fake(
        monkeypatch, [proposal(start[i], base), proposal(follow[i], change)]
    )
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    try:
        one = live.step(live.cursor, "turn", start[i])
        two = live.step(live.cursor, "turn", follow[i])
    finally:
        current_claim.reset(token)
    assert len(requests) == 2 and heard == [one["text"], two["text"]]
    assert two["sources"] and two["kind"] == "answer"
    assert all(x in two["text"] for x in spoken)
    assert live.session.public_history.queries.serial == 2


@pytest.mark.parametrize(
    "family,fields",
    [
        ("locker", {"size": "medium", "location_category": "d"}),
        ("transfer", {"direction": "outward", "channel": "neft", "amount": 30000}),
    ],
)
def test_total_cannot_silently_price_one_unit(live, monkeypatch, family, fields):
    q = (
        "Annual rent for five medium lockers in D combined?"
        if family == "locker"
        else "Total fee for sending thirty thousand five times by NEFT?"
    )
    obj = {
        "operation": "new",
        "family": family,
        "fact": "total",
        "shared": {k: [v, q] for k, v in fields.items()},
    }
    bad = raw({"question": q, "type": "public", "query": obj})
    requests = fake(monkeypatch, [bad, bad])
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    try:
        view = live.step(live.cursor, "turn", q)
    finally:
        current_claim.reset(token)
    assert len(requests) == 2 and not heard and view["kind"] == "clarify"
    assert "quantity" in requests[-1][1]["messages"][-1]["content"]
    assert "₹" not in view["text"] and not view["sources"]


@pytest.mark.parametrize("winner", ["openai", "meta"])
def test_hedge_grounded_winner_only(live, monkeypatch, winner):
    from threading import Event
    from time import sleep

    started = Event()
    cancelled = Event()
    deadlines = []
    fake(monkeypatch, [])
    monkeypatch.setenv("BV_HEDGE_SECONDS", "0.035")

    def send(model, provider, url, request, deadline, progress):
        deadlines.append(deadline)
        if provider == "meta":
            started.set()
        else:
            assert started.wait(1)
        if provider != winner and model.cancel.wait(1):
            cancelled.set()
        return VALID, {}

    heard = []
    marker = current_claim.set(lambda text, *_: heard.append(text))
    try:
        with patch.object(cache_writer, "receive", send):
            view = live.step(live.cursor, "turn", QUESTION)
        assert cancelled.wait(1)
        sleep(0.02)
    finally:
        current_claim.reset(marker)
    assert len(deadlines) == 2 and deadlines[0] == deadlines[1]
    assert heard == [view["text"]] and view["kind"] == "answer"
    diag = live.session.provider.samples[-1]
    assert diag["hedged"] and diag["answered_by"]["provider"] == winner
    assert len(live.session.public_history) == 1


def test_hedge_bad_grounding_loses_to_primary(live, monkeypatch):
    from time import sleep

    fake(monkeypatch, [])
    monkeypatch.setenv("BV_HEDGE_SECONDS", "0.025")

    def send(model, provider, *args):
        if provider == "openai":
            sleep(0.15)
            return VALID, {}
        return raw(draft(QUESTION, "unknown:7")), {}

    with patch.object(cache_writer, "receive", send):
        view = live.step(live.cursor, "turn", QUESTION)
    assert view["kind"] == "answer"
    assert live.session.provider.samples[-1]["answered_by"]["provider"] == "openai"


def test_hedge_expiry_is_one_deadline(live, monkeypatch):
    fake(monkeypatch, [])
    live.session.provider.writer_deadline = 0.25
    monkeypatch.setenv("BV_HEDGE_SECONDS", "0.02")

    def send(model, *args):
        model.cancel.wait(1)
        raise TimeoutError

    start = monotonic()
    with patch.object(cache_writer, "receive", send):
        view = live.step(live.cursor, "turn", QUESTION)
    assert monotonic() - start < 0.8
    assert view["kind"] == "clarify" and not view["sources"]


def test_simple_writer_retains_tenure_and_resets(live, monkeypatch):
    from dialogue.accessibility import INSTRUCTION

    requests = fake(monkeypatch, [429, VALID, VALID])
    live.step(live.cursor, "turn", "simple words please")
    view = live.speech(live.cursor, QUESTION)
    assert "12 months to 60 months" in view["text"]
    assert len(requests) == 2
    for _, request in requests:
        assert [m["content"] for m in request["messages"]].count(INSTRUCTION) == 1
    live.speech(live.cursor, "normal")
    live.step(live.cursor, "turn", QUESTION)
    assert len(requests) == 3 and INSTRUCTION not in str(requests[-1])
