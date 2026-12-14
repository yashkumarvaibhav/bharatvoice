"""Check committed measurements without feeding any holdout question to dialogue."""

import json

from scripts.summary_04b import MARK, OUT, REPORT, read, summary


def test_report_matches_evidence():
    assert MARK + REPORT.read_text().split(MARK)[1] == summary()
    for name in ("rules", "openai"):
        path = OUT / name
        scripts = read(path / "journeys.jsonl")
        changes = [s for s in scripts if s["id"].startswith("change-")]
        assert len(changes) == 3
        for s in changes:
            assert s["checks"]["complete"] and s["writes"] == 1
            assert s["policy"][-4:] == [
                "CONFIRM_REQUIRED",
                "CANCELLED",
                "CONFIRM_REQUIRED",
                "APPLIED",
            ]
            assert s["final"]["block_state"] == "UNBLOCKED"
            assert s["final"]["atm"] and s["final"]["pos"] and not s["final"]["ecom"]
        for engine in ("reference", "openai"):
            history = [
                r
                for r in read(path / f"{engine}.jsonl")
                if r["id"].startswith("TC6.04-")
            ]
            assert len(history) == 2
            for r in history:
                assert r["observed"]["above"] == 5000
                assert r["observed"]["scope"] == {"days": "7"}


def test_charges_match_recorded_requests():
    stages = {
        "smoke": read(OUT / "openai-smoke.jsonl"),
        "comparison": read(OUT / "first-openai/time.jsonl"),
        "recheck": read(OUT / "openai/time.jsonl"),
        "blind": read(OUT / "openai/blind-time.jsonl"),
        "live": [
            s
            for i in (1, 2)
            for s in json.loads((OUT / f"socket-{i}.json").read_text())["llm"]
        ],
    }
    for provider, stage, n, cost, prompt, output in json.loads(
        (OUT / "usage.json").read_text()
    ):
        if provider != "openai" or stage not in stages:
            continue
        rows = stages[stage]
        assert n == sum(r["status"] != "reuse" for r in rows)
        assert prompt == sum(r.get("prompt", 0) for r in rows)
        assert output == sum(r.get("completion", 0) for r in rows)
        assert cost >= prompt * 750 + output * 4500
