"""Offline interruption retries and SIMULATED product-mode integration."""

import asyncio
import json
from contextlib import nullcontext
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from dialogue import budget
from kb import compact
from scripts.benchmark import interrupt
from tests.test_cache_stream import QUESTION, VALID, fake
from voice import speech_usage


def test_timeout_isolated_to_scenario(monkeypatch, capsys):
    db = Mock()
    db.execute.return_value.fetchone.return_value = (0,)
    monkeypatch.setattr(interrupt, "sandbox", lambda: nullcontext((db, [{}])))
    nested = ExceptionGroup(
        "hidden", [ExceptionGroup("hidden", [httpx.ReadTimeout("hidden")])]
    )
    play = AsyncMock(
        side_effect=[
            httpx.ConnectTimeout("hidden"),
            TimeoutError("hidden"),
            nested,
            nested,
            {"id": "switch", "writes": 0},
            {"id": "cancel", "writes": 0},
        ]
    )
    monkeypatch.setattr(interrupt, "play", play)
    sleep = AsyncMock()
    monkeypatch.setattr(asyncio, "sleep", sleep)
    asyncio.run(interrupt.run(interrupt.DEFAULT, False))
    out = capsys.readouterr().out
    assert "hidden" not in out
    rows = [json.loads(s) for s in out.splitlines()]
    assert [r["id"] for r in rows] == ["deposit", "switch", "cancel"]
    assert [r["attempts"] for r in rows] == [3, 2, 1]
    assert rows[0]["error"] == "provider_timeout" and rows[0]["next"] is None
    assert [args.args[0] for args in sleep.await_args_list] == [0.5, 1.0, 0.5]
    assert all(c.args[-1] == "rules" for c in play.await_args_list)


def test_no_retry_after_write_or_budget_limit(monkeypatch):
    db = Mock()
    db.execute.return_value.fetchone.return_value = (1,)
    row = next(interrupt.scenarios(interrupt.DEFAULT))
    play = AsyncMock(
        side_effect=[
            TimeoutError(),
            budget.Limit(),
            ExceptionGroup("mixed", [TimeoutError(), ValueError()]),
        ]
    )
    monkeypatch.setattr(interrupt, "play", play)

    def run():
        return asyncio.run(interrupt.scenario(db, None, row, False, None, "rules"))

    assert not run()["no_action_ran"]
    with pytest.raises(budget.Limit):
        run()
    with pytest.raises(ExceptionGroup):
        run()
    assert play.await_count == 3


def test_product_requires_authorized_provider_mode(monkeypatch):
    with pytest.raises(ValueError, match="paid"):
        asyncio.run(interrupt.run(interrupt.DEFAULT, False, "product"))
    monkeypatch.setenv("CI", "true")
    with pytest.raises(RuntimeError, match="CI"):
        asyncio.run(interrupt.run(interrupt.DEFAULT, True, "product"))


def test_paid_caps_persist(tmp_path, monkeypatch):
    for name in ("CI", "GITHUB_ACTIONS", "DAILY_CENTS", "TOTAL_CENTS"):
        monkeypatch.delenv(name, raising=False)
    for module, attr in [
        (budget, "PATH"),
        (budget, "DEMO_CAPS"),
        (speech_usage, "PATH"),
        (speech_usage, "CAPS"),
    ]:
        monkeypatch.setattr(module, attr, getattr(module, attr))
    monkeypatch.setattr(interrupt, "STATE", tmp_path)
    monkeypatch.setenv("GNANI_API_KEY", "synthetic-only")
    interrupt.configure_paid()
    budget.reserve("openai", "writer", 91_000_000)
    speech_usage.reserve("gnani", "tts", 16666)
    interrupt.configure_paid()
    with pytest.raises(budget.Limit):
        speech_usage.reserve("openai", "tts", 30)
    with pytest.raises(budget.Limit):
        speech_usage.reserve("gnani", "tts", 1)


def test_product_stream_calls_frozen_writer_with_fallback(monkeypatch, simulation, db):
    monkeypatch.setenv("DATABASE_URL", simulation[0])
    monkeypatch.setenv("DIALOGUE", "cascade")
    monkeypatch.setattr(
        compact, "retrieve_compact", lambda *_: compact.pack([["assets-p9"]])
    )
    requests = fake(monkeypatch, [httpx.ReadTimeout("timeout"), VALID, VALID])

    class Audio:
        async def speak(self, *args):
            yield b"\x00\x10" * 16000

    async def synth(*args):
        return [b"\x00\x10" * 1600] * 5 + [bytes(3200)] * 15

    async def feed(stream, frames, text, lang):
        stream.asr.reference = interrupt.Transcript(text, lang, True)
        for frame in frames:
            await stream.frame(frame)
            await asyncio.sleep(0)

    monkeypatch.setattr(interrupt, "synth", synth)
    monkeypatch.setattr(interrupt, "feed", feed)
    row = {
        "id": "loan",
        "language": "en",
        "utterance": QUESTION,
        "follow_up": QUESTION,
        "cut_in_ms": 10,
    }
    result = asyncio.run(interrupt.scenario(db, None, row, False, Audio(), "product"))
    assert result["dialogue"] == "product" and result["no_action_ran"]
    assert [body["model"] for _, body in requests][:2] == [
        "gpt-6-luna",
        "muse-ember-1.1",
    ]
    assert result["next"] and result["active_at_cut"]
