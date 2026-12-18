"""Offline replay of the recorded 10a evidence. Never contact a provider."""

import json

from app.languages import REGIONAL
from scripts.benchmark.language_summary import build
from scripts.benchmark.languages import OUT, rows


def test_regional_summary():
    data = json.loads((OUT / "summary.json").read_text())
    assert data == build()
    for name in ("pilot", "public", "judge", "journeys", "speech"):
        records = rows(name)
        assert len(records) == len((OUT / (name + ".jsonl")).read_text().splitlines())
    for row in rows("journeys").values():
        assert row["pass"] == all(row["checks"].values())
        assert all(step["bank"] == "SIMULATED" for step in row["steps"])
        for step in row["steps"]:
            if step["kind"] in {"read", "applied", "confirm"}:
                assert step["verified"] and step["protected"]
            if step["write_delta"]:
                assert step["kind"] == "applied" and step["write_delta"] == 1
    for k in REGIONAL:
        assert rows("speech")[k]["synthetic"]
        assert k + "-pilot" in rows("pilot")
    assert set(rows("judge")) == {
        key
        for key, row in (rows("pilot") | rows("public")).items()
        if row["status"] == "completed"
    }
