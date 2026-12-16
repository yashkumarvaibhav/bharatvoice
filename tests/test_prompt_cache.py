"""Capture SIMULATED HTTP bodies through the actual OpenAI adapters, entirely offline."""

import json
import logging
from contextlib import nullcontext
from hashlib import sha256

import httpx
import pytest

from app.serve import SafeLog
from dialogue import (
    answers,
    budget,
    cache_writer,
    generation,
    probe,
    prompt_cache,
    writer,
)
from dialogue.call_state import CallState
from dialogue.llm import Model
from kb.pack import evidence

TURNS = {
    "en": (
        "Regular FD rate for one year?",
        "Now for two years?",
        "Actually the depositor is 68",
        "Try a senior FD instead",
    ),
    "hi": (
        "एफडी का ब्याज कितना है?",
        "पंद्रह महीने के लिए?",
        "और वरिष्ठ नागरिकों के लिए?",
        "इसके बदले एक साल के लिए?",
    ),
    "hinglish": (
        "Altura card ki fee?",
        "Aur Plus ke liye?",
        "Dono compare kar do",
        "Ab FD ka rate kya hai?",
    ),
}


def test_actual_kb_wire_prefix(monkeypatch):
    raw = []

    def capture(request):
        raw.append(request.content)
        body = json.loads(request.content)
        usage = {
            "prompt_tokens": 73000,
            "completion_tokens": 50,
            "prompt_tokens_details": {"cached_tokens": 65700},
        }
        if body.get("stream"):
            text = json.dumps(
                {
                    "parts": [
                        {
                            "type": "clarify",
                            "question": "public question",
                            "clarify": "Which deposit?",
                        }
                    ]
                }
            )
            event = {
                "usage": usage,
                "choices": [{"finish_reason": "stop", "delta": {"content": text}}],
            }
            return httpx.Response(
                200,
                content=(
                    "data: " + json.dumps(event) + "\n\ndata: [DONE]\n\n"
                ).encode(),
            )
        return httpx.Response(
            200,
            json={
                "usage": usage,
                "choices": [
                    {"finish_reason": "stop", "message": {"content": '{"parts":[]}'}}
                ],
            },
        )

    model = Model("openai")
    monkeypatch.delenv("META_MODEL_API_KEY", raising=False)
    monkeypatch.setattr(budget, "reserve", lambda *_: 1)
    monkeypatch.setattr(budget, "settle", lambda *a, **kw: None)
    monkeypatch.setattr(prompt_cache, "window", prompt_cache.CacheWindow())
    with httpx.Client(transport=httpx.MockTransport(capture)) as client:
        model.client = client
        monkeypatch.setattr(cache_writer, "client_for", lambda *_: nullcontext(client))
        for language, questions in TURNS.items():
            history = CallState()
            for n, q in enumerate(questions):
                before = len(raw)
                generation.propose(model, q, language, history=history)
                assert len(raw) == before + 1
                messages = json.loads(raw[-1])["messages"]
                assert messages[1]["content"].startswith(
                    "Reply language: " + generation.LANG[language]
                )
                assert messages[-1] == {"role": "user", "content": q.casefold()}
                assert len(messages) == 3 + 2 * n
                if n:
                    assert messages[-3]["content"] == questions[n - 1].casefold()
            # Explicit repair mode remains callable by older integrations.
            # Even a partial/changed instruction cannot replace message zero.
            correction = "Restrict the answer to the following allowed row: " + (
                "rates-2-0-10:2" if language == "hi" else "rates-2-0-9:1"
            )
            data = {
                "mode": "CACHE",
                "reply_language": generation.LANG[language],
                "caller": questions[-1],
                "correction": correction,
                "conditions": history.frame,
            }
            writer.completion(
                model,
                "correction",
                probe.SYSTEM + "Only these rows",
                data,
                generation.CACHE_PLAN,
                900,
            )
            assert json.loads(raw[-1])["messages"][-1] == {
                "role": "system",
                "content": correction,
            }
        assert len(raw) == 15
        generation.plan(
            model,
            {"caller": "personal loan terms?", "reply_language": generation.LANG["en"]},
            {},
        )
        assert (
            json.loads(json.loads(raw[-1])["messages"][-1]["content"])["mode"] == "PLAN"
        )
        writer.completion(
            model,
            "writer",
            generation.core(),
            {
                "mode": "ANSWER",
                "requests": [{"question": "how long?"}],
                "sections": "public evidence",
            },
            generation.PLAN,
            2200,
        )
        writer.completion(
            model,
            "writer",
            writer.WRITE,
            {
                "rows": [evidence(answers.approved_passages()["assets-p9"])],
                "language": "hi",
                "question": "लोन की अवधि क्या है?",
            },
            writer.ANSWER,
            850,
        )
    assert len(raw) == 18
    assert len({json.loads(body)["messages"][-1]["content"] for body in raw}) >= 12
    publication = probe.prefix()
    assert "ROW DIRECTORY:\n" in publication and "KNOWLEDGE BASE:\n" in publication
    assert (
        sha256(publication.encode()).hexdigest()
        == "21097791b74a256247bb3ee4c407e00a08c6870f42e9911b5a2730fa8955ec0d"
    )
    # Pin the exact directory and KB bytes from b79f292 independently.
    assert (
        sha256(publication.split("ROW DIRECTORY:\n", 1)[1].encode()).hexdigest()
        == "097b97ef6e0acb1551d9c1c2e8f62da6559fb9db4b5f9886a7f1947132b5ffd6"
    )
    expected = {"role": "system", "content": publication}
    leading = (
        b'{"messages":['
        + json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode()
        + b","
    )
    for wire in raw:
        # Compare actual serialized bytes including message framing, without
        # printing the entire publication on an assertion failure.
        assert wire.startswith(leading)
        payload = json.loads(wire)
        assert payload["messages"][0] == expected
        assert payload["prompt_cache_retention"] == "24h"
        assert (
            payload["prompt_cache_key"]
            == sha256((answers.DIGEST + publication).encode()).hexdigest()
        )
    receipts = [s for s in model.samples if s.get("prompt")]
    assert len(receipts) == len(raw) and all(s["cache_ratio"] == 0.9 for s in receipts)


def test_rolling_warning_and_safe_demo_log(caplog):
    guard = prompt_cache.CacheWindow()
    caplog.set_level(logging.INFO, logger=prompt_cache.LOG.name)
    for i in range(9):
        sample = {}
        guard.record(sample, 100, 100 if i < 6 else 0)
        assert sample["cache_ratio_10"] is None
    guard.record(sample, 100, 0)
    assert sample["cache_ratio_10"] == 0.6 and not any(
        r.levelno >= logging.WARNING for r in caplog.records
    )
    guard.record(sample, 200, 0)
    assert sample["cache_ratio_10"] == pytest.approx(500 / 1100)
    last = caplog.records[-1]
    assert last.levelno == logging.WARNING
    formatter = SafeLog()
    assert "cache_ratio=1.000000" in formatter.format(caplog.records[0])
    last.msg = "private fixture"
    assert (
        formatter.format(last)
        == "SIMULATED service WARNING OpenAI KB cache_ratio=0.000000 cache_ratio_10=0.454545"
    )
    last.name = "httpx"
    assert formatter.format(last) == "SIMULATED service WARNING"
    for _ in range(10):
        guard.record(sample, 100, 100)
    assert sample["cache_ratio_10"] == 1 and caplog.records[-1].levelno == logging.INFO


def test_fallback_usage_does_not_enter_openai_window(monkeypatch):
    window = prompt_cache.CacheWindow()
    monkeypatch.setattr(prompt_cache, "window", window)
    monkeypatch.setenv("META_MODEL_API_KEY", "fixture")
    monkeypatch.setattr(budget, "reserve", lambda *_: 1)
    monkeypatch.setattr(budget, "settle", lambda *a, **kw: None)
    monkeypatch.setattr(budget, "release", lambda *_: True)

    def receive(model, provider, *args):
        if provider == "openai":
            raise TimeoutError
        return '{"parts":[{"type":"clarify","question":"rate?"}]}', {
            "prompt_tokens": 73000,
            "completion_tokens": 10,
        }

    monkeypatch.setattr(cache_writer, "receive", receive)
    model = Model("openai")
    generation.propose(model, "rate?", "en")
    assert [s.get("provider") for s in model.samples[:2]] == ["openai", "meta"]
    assert not window.receipts
