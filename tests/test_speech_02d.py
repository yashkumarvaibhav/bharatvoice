"""Replay numeric evidence, with no audio, account or network required."""

import json

import pytest

from app import live
from scripts.benchmark import interrupt
from scripts.benchmark.speech_compare import OUT, aggregate, choose, inputs, lines
from voice import routing, speech_usage


def test_historical_paired_results():
    asr = lines(OUT / "asr.jsonl")
    tts = lines(OUT / "tts.jsonl")
    summary = aggregate(asr, tts)
    assert summary == json.loads((OUT / "summary.json").read_text())
    assert summary["en"]["selected"] == "openai"
    with pytest.raises(ValueError, match="Unpaired"):
        aggregate(asr[:-1], tts)


def test_owner_routes_override_english_benchmark(monkeypatch):
    monkeypatch.setenv("SPEECH", "gnani")
    for lang in ("EN", "HI", "HINGLISH"):
        monkeypatch.delenv("SPEECH_" + lang, raising=False)
    asr, tts = live.providers()
    assert (
        asr.routes
        == tts.routes
        == routing.DEFAULTS
        == {"en": "gnani", "hi": "gnani", "hinglish": "gnani"}
    )
    monkeypatch.setenv("SPEECH_HI", "openai")
    asr, tts = live.providers()
    assert asr.routes == tts.routes and tts.routes["hi"] == "openai"
    assert asr.for_call().openai is not asr.openai
    monkeypatch.setenv("SPEECH_HI", "invalid")
    with pytest.raises(ValueError):
        live.providers()


def test_strict_decision_thresholds():
    baseline = {
        "words": 100,
        "word_errors": 2,
        "first_ms": {"p50": 100},
        "speech_inr": 1,
    }
    tie = baseline | {"word_errors": 4, "first_ms": {"p50": 400}}
    assert choose(tie, baseline)["selected"] == "gnani"
    for change in (
        {"word_errors": 5},
        {"first_ms": {"p50": 401}},
        {"speech_inr": 1.01},
    ):
        assert choose(tie | change, baseline)["selected"] == "openai"


def test_owner_script(tmp_path, monkeypatch):
    owner = tmp_path / "bench/owner"
    (owner / "audio").mkdir(parents=True)
    (owner / "SCRIPT.md").write_text("| 08 | hi | नमस्ते |\n")
    (tmp_path / "bench/unverified.jsonl").touch()
    (owner / "audio/08.wav").touch()
    monkeypatch.chdir(tmp_path)
    ((ref, path),) = inputs()
    assert ref["text"] == "नमस्ते" and ref["status"] == "owner" and path.name == "08.wav"


def test_receipts():
    bill = json.loads((OUT / "usage.json").read_text())
    for provider, cap in speech_usage.CAPS.items():
        rows = [r for r in bill["calls"] if r["provider"] == provider]
        assert sum(r["cost"] for r in rows) == bill["nano_totals"][provider] <= cap
        for row in rows:
            assert (
                speech_usage.price(provider, row["stage"], row["units"])
                == row["cost"]
                <= row["reserved"]
            )
    for name in ("offline", "interrupt"):
        rows = lines(OUT / (name + ".jsonl"))
        assert [r["id"] for r in rows] == [
            r["id"] for r in interrupt.scenarios(interrupt.DEFAULT)
        ]
        assert all(
            r["active_at_cut"] and r["stop_ms"] >= 0 and r["writes"] == 0 and r["next"]
            for r in rows
        )
        assert (
            rows[0]["return_offered"]
            and rows[2]["pending_before"] == 1
            and rows[2]["pending_after"] == 0
        )


def test_fix1_product_receipts():
    rows = lines(OUT / "fix1/product.jsonl")
    assert [r["id"] for r in rows] == [
        s["id"] for s in interrupt.scenarios(interrupt.DEFAULT)
    ]
    assert all(
        r["routes"] == routing.DEFAULTS
        and r["dialogue"] == "product"
        and 1 <= r["attempts"] <= 3
        and r["active_at_cut"]
        and r["stop_ms"] >= 0
        and r["writes"] == 0
        and r["pending_after"] == 0
        for r in rows
    )
    assert rows[0]["return_offered"] and rows[-1]["pending_before"] == 1
    bill = json.loads((OUT / "fix1/usage.json").read_text())
    gnani = bill["gnani"]
    assert (
        sum(r["cost"] for r in gnani["calls"])
        == gnani["nano_totals"]["gnani"]
        <= 30_000_000_000
    )
    demo = bill["demo"]
    assert sum(r["cost"] for r in demo["charges"]) == demo["nanodollars"] <= 100_000_000
    assert sum(len(r["writers"]) for r in rows) == sum(
        r["stage"].startswith("writer-") for r in demo["charges"]
    )


def test_fix2_onset():
    runs = OUT / "fix2"
    cases = lines(runs / "stop-local.jsonl")
    assert {r["language"] for r in cases} == set(routing.DEFAULTS)
    for row in cases + lines(runs / "stop.jsonl"):
        assert row["active_at_cut"] and not row["explicit_stop"]
        assert 0 < row["stop_ms"] <= 200 and row["no_action_ran"]
