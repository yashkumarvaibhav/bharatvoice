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
