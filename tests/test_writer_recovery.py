"""Offline provider errors, cancellation and key routing with an isolated SIMULATED ledger."""

import asyncio
import os

import httpx
import pytest

from dialogue import budget, cache_writer
from dialogue.grounding import Rejected
from dialogue.llm import Model
from scripts.benchmark.multilingual import development_headers


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    for k in ("CI", "GITHUB_ACTIONS", "META_MODEL_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(budget, "PATH", tmp_path / "ledger")
    monkeypatch.setattr(budget, "DEMO_CAPS", None)
    budget.configure_demo(budget.PATH, 150, 150)
    return budget


@pytest.mark.parametrize(
    "code", ["rate_limit_exceeded", "insufficient_quota", "billing_hard_limit_reached"]
)
def test_http_failure_diagnostics_and_reuse(code, ledger, monkeypatch):
    model = Model("openai")

    def fail(request):
        return httpx.Response(
            429, json={"error": {"code": code, "message": "private payload"}}
        )

    model.client = httpx.Client(transport=httpx.MockTransport(fail))
    try:
        for _ in range(10):
            with pytest.raises(Rejected):
                cache_writer.answer(
                    model,
                    "test",
                    {"caller": "fd tenure?", "reply_language": "English"},
                    1800,
                )
        assert all(
            s["status"] == 429 and s["error_code"] == code and s["released"]
            for s in model.samples
        )
        assert "private payload" not in str(model.samples)
        assert ledger.totals()[0][3] == 0
        ledger.check_available(1_500_000_000)
    finally:
        model.close()


@pytest.mark.parametrize(
    "error", [TimeoutError, asyncio.CancelledError, httpx.ReadTimeout]
)
def test_failed_or_cancelled_request(error, ledger, monkeypatch):
    def fail(*args):
        raise error("private payload")

    monkeypatch.setattr(cache_writer, "receive", fail)
    model = Model("openai")
    with pytest.raises((Rejected, asyncio.CancelledError)):
        cache_writer.answer(
            model, "test", {"caller": "fd tenure?", "reply_language": "English"}, 1800
        )
    assert ledger.totals()[0][3] == 0 and model.samples[-1]["released"]
    assert model.samples[-1]["error_code"] == error.__name__


def test_release_never_refunds_receipt(ledger):
    ticket = ledger.reserve("openai", "writer", 1000000)
    with pytest.raises(TimeoutError), ledger.provider_attempt(ticket):
        ledger.settle(ticket, 100, 50)
        raise TimeoutError
    assert not ledger.release(ticket)
    assert ledger.totals()[0][3] == 300000


def test_key_selection(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", os.urandom(8).hex())
    monkeypatch.setenv("OPENAI_API_KEY_DEMO", os.urandom(8).hex())
    monkeypatch.delenv("BV_EVAL_KEY", raising=False)
    for key, name in [
        (None, "OPENAI_API_KEY_DEMO"),
        ("dev", "OPENAI_API_KEY"),
        ("demo", "OPENAI_API_KEY_DEMO"),
    ]:
        if key:
            monkeypatch.setenv("BV_EVAL_KEY", key)
        assert development_headers()["Authorization"] == "Bearer " + os.environ[name]
    monkeypatch.setenv("BV_EVAL_KEY", "other")
    with pytest.raises(ValueError):
        development_headers()


def test_speech_failures_release(ledger, monkeypatch):
    from voice import openai_speech

    monkeypatch.setattr(openai_speech, "headers", dict)

    async def run():
        asr = openai_speech.Realtime(capped=True)

        async def fail_open(*args):
            raise TimeoutError

        monkeypatch.setattr(asr, "open", fail_open)
        with pytest.raises(TimeoutError):
            await anext(asr.listen(None))
        voice = openai_speech.MiniSpeech(capped=True)

        async def partial(*args):
            yield b"first"
            raise TimeoutError

        monkeypatch.setattr(voice, "_synthesize", partial)
        stream = voice.speak("synthetic", "en")
        await anext(stream)
        await stream.aclose()

    asyncio.run(run())
    assert len(ledger.totals()) == 2 and all(r[3] == 0 for r in ledger.totals())


def test_paid_replay_separates_billing_uncertainty_from_ledger(ledger, monkeypatch):
    from scripts.benchmark.probe_validation import EvaluationSamples

    monkeypatch.setattr(ledger, "CAPS", ledger.CAPS.copy())
    model = Model("openai")
    model.samples = EvaluationSamples()

    def fail(*args):
        raise TimeoutError

    monkeypatch.setattr(cache_writer, "receive", fail)
    limit = ledger.CAPS["openai"]
    with pytest.raises(Rejected):
        cache_writer.answer(
            model,
            "instructions",
            {"caller": "fd tenure?", "reply_language": "English"},
            1800,
        )
    assert ledger.totals()[0][3] == 0
    assert ledger.CAPS["openai"] == limit - model.samples[-1]["unreceipted_bound"]
