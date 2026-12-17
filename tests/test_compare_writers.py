"""No inference network, even with credentials. SIMULATED validation writer fixtures."""

import json

import httpx
import pytest

from dialogue import budget, cache_writer
from dialogue.generation import propose
from dialogue.llm import Model
from tests.test_cache_stream import CLAIM, QUESTION, VALID, fake


@pytest.mark.parametrize("preset", cache_writer.WRITERS)
@pytest.mark.parametrize("bad", ["", "{", '{"parts":[]}'])
def test_single_provider_retry_and_checked_speech(monkeypatch, preset, bad):
    valid = json.dumps({"reply": "", "parts": json.loads(VALID)["parts"]})
    requests = fake(monkeypatch, [bad, valid])
    model = Model("openai")
    model.comparison_writer = preset
    (part,) = propose(model, QUESTION, "en")
    assert part.reply.text == CLAIM["say"]
    from dialogue.planner import FOLLOWUPS

    for _, body in requests:
        assert FOLLOWUPS in body["messages"][1]["content"]
        if preset == "ember":
            assert "prompt_cache_retention" not in body
        else:
            assert body["prompt_cache_retention"] == "24h"
    writer, reasoning = cache_writer.WRITERS[preset]
    assert len(requests) == 2 and all(
        host in writer[2]
        and body["model"] == writer[1]
        and body.get("reasoning_effort") == reasoning
        for host, body in requests
    )
    assert model.samples[0]["status"] == ("invalid" if bad else "empty")
    assert model.samples[1]["blank_reply"] and model.samples[1]["attempt"] == 2


@pytest.mark.parametrize("failures", [[429], ["", "{"]])
def test_no_fallback_after_failure(monkeypatch, failures):
    requests = fake(monkeypatch, [*failures, VALID])
    model = Model("openai")
    model.comparison_writer = "luna-low"
    (part,) = propose(model, QUESTION, "en")
    assert len(requests) == len(failures)
    assert part.reply.text and part.reply.kind == "clarify"
    assert model.samples[-1]["blocked"]


def test_cache_usage_and_returned_model(tmp_path, monkeypatch):
    for k in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(budget, "PATH", tmp_path / "test.sqlite3")
    monkeypatch.setattr(budget, "DEMO_CAPS", None)

    def handle(request):
        event = {
            "model": "gpt-6-luna-snapshot",
            "choices": [{"delta": {"content": VALID}, "finish_reason": "stop"}],
            "usage": {
                "prompt_tokens": 3000,
                "completion_tokens": 50,
                "prompt_tokens_details": {
                    "cached_tokens": 2000,
                    "cache_write_tokens": 100,
                },
                "completion_tokens_details": {"reasoning_tokens": 10},
            },
        }
        return httpx.Response(200, content="data: " + json.dumps(event) + "\n\n")

    model = Model("openai")
    model.comparison_writer = "luna-default"
    model.client = httpx.Client(transport=httpx.MockTransport(handle))
    try:
        assert propose(model, QUESTION, "en")[0].reply.text == CLAIM["say"]
        sample = model.samples[0]
        assert sample["reported_model"] == "gpt-6-luna-snapshot"
        assert sample["cache_ratio"] == 2 / 3 and sample["reasoning_tokens"] == 10
        assert sample["nanodollars"] == budget.totals()[0][3] == 147500
    finally:
        model.close()


def test_compact_wire_has_fixed_prefix_and_complete_groups(monkeypatch):
    from dialogue import probe
    from kb import compact

    requests = fake(monkeypatch, [VALID, VALID, VALID])
    query = iter([["assets-p9", "rates-2-0-10"], ["assets-p9", "rates-6-0-6"]])
    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([next(query)])
    )
    model = Model("openai")
    model.comparison_writer = "luna-low"
    for mode in ["compact", "compact", "whole"]:
        model.knowledge_mode = mode
        model.kb_dsn = "test"
        assert propose(model, QUESTION, "en")[0].reply.text == CLAIM["say"]
    a, b, c = [body for _, body in requests]
    assert all(body["prompt_cache_retention"] == "24h" for body in (a, b, c))
    assert a["prompt_cache_key"] == b["prompt_cache_key"] != c["prompt_cache_key"]
    assert (
        a["messages"][0]
        == b["messages"][0]
        == {"role": "system", "content": probe.COMPACT_SYSTEM}
    )
    assert c["messages"][0]["content"] == probe.prefix()
    assert len(json.dumps(a)) < len(json.dumps(c)) / 8
    assert "rates-2-0-10 #" not in str(a) and "[rates-2-0-2]" in str(a)
    assert "rates-2-0-10" not in str(b) and "rates-6-0-6" not in str(a)
    assert "Platinum Business Current Account" in str(b)
    assert "rates-6-0-6 #" in str(b)


def test_pricing_and_no_zero_cost_on_timeout():
    from scripts.benchmark.compare_writers import measurements, projection

    assert projection((6000 * 0.07 + 550 * 0.35) / 1e6) == pytest.approx(1.595304058)
    usage = measurements(
        [
            {"nanodollars": 150, "prompt": 10, "cached": 2, "completion": 2},
            {"unreceipted_bound": 500},
        ]
    )
    assert usage["upper_usd"] == 650 / 1e9 and usage["cache_ratio"] == 0.2


def test_simulated_matrix(monkeypatch, tmp_path, simulation, db):
    from contextlib import nullcontext

    from kb import compact
    from scripts.benchmark import compare_writers as compare

    monkeypatch.setattr(
        compare.rubrics, "database", lambda: nullcontext((db, simulation[1][0]))
    )
    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([["assets-p9"]])
    )
    cases = [
        {
            "id": "public",
            "question": QUESTION,
            "language": "en",
            "supported": True,
            "passages": ["assets-p9"],
        }
    ]
    requests = fake(monkeypatch, [VALID] * 8)
    for preset in cache_writer.WRITERS:
        for mode in ("compact", "whole"):
            result = compare.run_cell(
                cases, {}, tmp_path, preset, mode, "test", True, 30
            )
            assert result["structural"]["R2"] == {"pass": 1, "n": 1}
            assert result["turns"] == result["writer_turns"] == 1
            assert result["attempts"] == {"ok": 1}
            path = tmp_path / f"{preset}-{mode}.jsonl"
            turn = compare.rubrics.read(path)[0]["turns"][0]
            assert (
                turn["proposals"] == [VALID]
                and turn["model"] == cache_writer.WRITERS[preset][0][1]
            )
            assert turn["reply"] == CLAIM["say"]
            assert path.stat().st_mode & 0o077 == 0
            db.execute("DROP TABLE initial_controls")
    assert len(requests) == 8


def test_observed_fallback_and_recovery_included_once():
    from scripts.benchmark.compare_writers import WRITERS, measurements

    receipts = [
        {"stage": "writer", "nanodollars": 600},
        {
            "stage": "writer",
            "model": WRITERS["ember"][0][1],
            "fallback_reason": "timeout",
            "nanodollars": 80,
        },
        {"stage": "writer", "model": WRITERS["ember"][0][1], "nanodollars": 70},
        {"stage": "writer", "recovery": True, "nanodollars": 120},
        {"stage": "embedding", "recovery": True, "nanodollars": 20},
        {"stage": "embedding", "recovery": True, "unreceipted_bound": 500},
    ]
    usage = measurements(receipts)
    assert usage["usd"] == 890 / 1e9 and usage["upper_usd"] == 1390 / 1e9
    assert usage["included"]["ember_fallback"]["nanodollars"] == 80
    assert usage["included"]["recovery_writer"]["nanodollars"] == 120
    assert usage["included"]["recovery_embedding"]["upper_usd"] == 520 / 1e9


def test_product_path_records_recovery_and_fallback(monkeypatch):
    from kb import compact
    from scripts.benchmark.compare_writers import annotate, evaluation_writer
    from tests.test_binding import draft, raw

    q = "What is the minimum balance for Swadesh savings?"
    gap = raw({"type": "not_in_kb", "team": "Accounts & Deposits", "question": q})
    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([["assets-p9"]])
    )
    monkeypatch.setattr(
        compact, "recover_compact", lambda *_: compact.pack([["rates-1-1-12"]])
    )
    for path in ["product", "comparison"]:
        model = evaluation_writer(path, "luna-low", "compact", "mock", 30)
        requests = fake(monkeypatch, [gap, raw(draft(q, "rates-1-1-12:1"))])
        try:
            propose(model, q, "en")
            turn = {"diagnostics": model.samples}
            annotate(turn, "luna-low", "compact")
            assert len(requests) == (2 if path == "product" else 1)
            assert turn["recovery"] == ("missing_fact" if path == "product" else None)
            assert turn["provider"] == "openai"
            if path == "product":
                assert turn["recovery_provider"]["model"] == "gpt-6-luna"
            model.samples.clear()
            fake(monkeypatch, [429, VALID])
            propose(model, QUESTION, "en")
            turn = {"diagnostics": model.samples}
            annotate(turn, "luna-low", "compact")
            assert turn["provider"] == ("meta" if path == "product" else None)
            if path == "product":
                assert turn["fallback_reason"] == "provider_unavailable"
        finally:
            model.close()


def test_hosted_call_matches_product_conversation(monkeypatch, simulation, db):
    from app import live
    from dialogue import hedge
    from scripts.benchmark import rubrics
    from scripts.benchmark.compare_writers import evaluation_writer

    dsn, customers = simulation
    monkeypatch.setenv("DATABASE_URL", dsn)
    monkeypatch.delenv("BV_KB_DSN", raising=False)
    monkeypatch.setenv("DIALOGUE", "cascade")
    monkeypatch.setenv("META_MODEL_API_KEY", "synthetic-only")
    monkeypatch.delenv("BV_HEDGE_SECONDS", raising=False)
    hosted = live.open_call(b"x" * 32)
    model = evaluation_writer("product", "luna-low", "compact", dsn, 30)
    sessions = []

    def capture(*args):
        call = live.LocalCall(*args)
        sessions.append(call.session)
        return call

    def configuration(session):
        writer = session.provider
        return (
            type(session),
            session.cascade,
            type(writer),
            writer.name,
            writer.stage,
            writer.semantic,
            writer.knowledge_mode,
            writer.kb_dsn,
            writer.writer_deadline,
            hedge.delay(writer),
            getattr(writer, "structured_queries", writer.knowledge_mode == "compact"),
            getattr(writer, "comparison_writer", None),
        )

    try:
        monkeypatch.setattr(rubrics, "LocalCall", capture)
        rubrics.conversation(
            {"id": "config", "language": "en", "type": "public", "turns": []},
            db,
            customers[0],
            model,
        )
        (evaluated,) = sessions
        assert evaluated.provider is model
        assert configuration(hosted.session) == configuration(evaluated)
        assert configuration(evaluated)[1:] == (
            True,
            Model,
            "openai",
            "live",
            True,
            "compact",
            dsn,
            cache_writer.LIMIT,
            3.5,
            True,
            None,
        )
    finally:
        model.close()
        hosted.session.provider.close()
        hosted.close()
        hosted.control.conn.close()
