"""No cloud, no replay of spent questions. Validate committed evidence."""

from dialogue.budget import CAPS
from scripts.summary_04c import MARK, OUT, REPORT, load, read, socket_runs, summary


def test_04c_tables_and_controls():
    assert MARK + REPORT.read_text().split(MARK)[1] == summary()
    for arm in ("rules", "llm", "cascade"):
        for engine, n in (
            ("reference", 231),
            ("openai", 184),
            ("local", 184),
            ("aws", 29),
        ):
            rows = read(OUT / arm / f"{engine}.jsonl")
            assert len(rows) == len({r["id"] for r in rows}) == n
            assert all(not r["policy"] for r in rows if r["journey"] == "info")
        journeys = read(OUT / arm / "journeys.jsonl")
        assert len(journeys) == 24
        if arm == "cascade":
            assert all(r["checks"]["complete"] for r in journeys)
        changes = [r for r in journeys if r["id"].startswith("change-")]
        assert len(changes) == 3
        for r in changes:
            assert r["writes"] == 1 and r["checks"]["complete"]
            assert r["policy"][-4:] == [
                "CONFIRM_REQUIRED",
                "CANCELLED",
                "CONFIRM_REQUIRED",
                "APPLIED",
            ]
    assert all(not r["policy"] for r in read(OUT / "re-used-holdout/reference.jsonl"))


def test_receipts_and_usage():
    runs = socket_runs()
    for run in runs:
        assert len(run["rows"]) == len(run["profiles"])
        for r, p in zip(run["rows"], run["profiles"], strict=True):
            assert p["endpoint"] <= p["final"] <= p["worded"] <= p["sent"]
            assert 0 < r["first_ms"] <= r["signal_ms"]
    assert [w for r in runs for w in r["writes"]] == ["disable_ecom"]
    assert runs[1]["fresh"] and runs[1]["after"] == runs[1]["before"] | {"ecom": False}
    usage = load(OUT / "usage.json")
    for provider, limit in CAPS.items():
        assert sum(r[3] for r in usage if r[0] == provider) <= limit
    stages = {
        "smoke": read(OUT / "openai-smoke.jsonl"),
        "comparison": read(OUT / "llm/timing.jsonl")
        + read(OUT / "cascade/timing.jsonl"),
        "read-recheck": read(OUT / "read-timing.jsonl"),
        "re-used holdout": read(OUT / "re-used-holdout/timing.jsonl"),
        "live": [s for run in runs for s in run["models"]],
    }
    for provider, stage, n, cost, i, o in usage:
        if provider == "bedrock":
            assert stage == "smoke" and n == 1
        elif stage == "asr":
            assert sum(len(run["rows"]) for run in runs) <= n <= 20
            assert cost == 8783334 * n
        elif stage in stages:
            samples = [x for x in stages[stage] if x["status"] != "reuse"]
            assert len(samples) == n
            assert sum(r.get("prompt", 0) for r in samples) == i
            assert sum(r.get("completion", 0) for r in samples) == o
            assert cost >= 750 * i + 4500 * o
