"""Check measured SIMULATED outputs only. Never reopen blind inputs in CI."""

import json
from pathlib import Path

from scripts.compare_dialogue import read
from scripts.evaluate_04d import OUT
from scripts.speech_scores import stats


def test_nonblind_replay():
    traces = read(OUT / "journeys.jsonl")
    assert len(traces) == 24 and all(t["checks"]["complete"] for t in traces)
    total = 0
    for name in ("reference", "openai", "aws", "local"):
        rows = read(OUT / f"{name}.jsonl")
        total += len(rows)
        baseline = read(Path("bench/results-04c/rules") / f"{name}.jsonl")
        for old, new in zip(baseline, rows, strict=True):
            assert old["id"] == new["id"]
            for check in ("accepted", "understood", "policy"):
                if old["checks"].get(check):
                    assert new["checks"].get(check)
            if new["journey"] == "info":
                assert not new["policy"]
    assert total == 628


def test_live_accounting():
    usage = json.loads((OUT / "usage.json").read_text())
    assert {r[0] for r in usage} == {"openai"}
    assert sum(r[3] for r in usage) <= 300_000_000
    n = 0
    for name in ("socket", "recheck"):
        sample = json.loads((OUT / f"{name}.json").read_text())
        assert sample["fresh"] and sample["writes"] == ["disable_ecom"]
        assert len(sample["rows"]) == len(sample["profiles"])
        assert stats([r["first_ms"] for r in sample["rows"]]) == sample["meaningful_ms"]
        n += len(sample["rows"])
    assert n <= next(r[2] for r in usage if r[1] == "asr") <= 15


def test_refusal_receipts():
    for name in ("dev", "blind-v3"):
        rows = read(OUT / f"{name}.jsonl")
        assert len({(r["case"], r["language"]) for r in rows}) == len(rows) == 33
        for row in rows:
            assert row["passed"] and not row["bank_calls"]
            assert row["audit"] == [row["expected"]] and row["queue"]
            assert not any(c.isdigit() for c in row["text"])
