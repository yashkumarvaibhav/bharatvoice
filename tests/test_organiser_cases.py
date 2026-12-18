"""Offline contract tests for the SIMULATED organiser benchmark."""

import json
from collections import Counter
from datetime import date

from scripts.benchmark.organiser_cases import FIXTURE, OUT, aggregate, calls, read
from scripts.benchmark.organiser_score import audit, score


def test_grouping():
    rows = read(FIXTURE)
    groups = calls(rows)
    assert len(groups) == 176
    assert Counter(x["language"] for x in rows) == {"en": 90, "hi": 90, "hinglish": 4}
    assert [r["id"] for r in groups["MTE-hi"]] == [
        "MTE.01-hi",
        "MTE.02-hi",
        "MTE.03-hi",
    ]
    assert all(len(b) == 1 for k, b in groups.items() if k.startswith(("TC", "MTH")))


def test_saved_scores():
    cases = read(FIXTURE)
    data = read(OUT / "results.jsonl")
    summary = json.loads((OUT / "summary.json").read_text())
    assert summary["first"] == aggregate([r.get("first", r) for r in data])
    assert summary["final"] == aggregate(data)
    for case, r in zip(cases, data, strict=True):
        assert case["id"] == r["id"]
        assert r["bank"] == "SIMULATED"
        assert r["kind"] in {
            "answer",
            "clarify",
            "verify",
            "confirm",
            "action",
            "transfer",
            "decline",
        }
        assert ("first" in r) == (r["call"] in summary["replayed"])
        for sample in [r, r.get("first", r)]:
            assert (
                score(case, sample.copy(), date.fromisoformat(summary["date"]))
                == sample
            )
            if case["journey"] == "info" or "KB " in case["expected_answer_source"]:
                assert sample["judge"]["model"] == "muse-ember-1.1"


def test_unsolicited_figure_and_unverified_read():
    case = read(FIXTURE)[0]
    row = read(OUT / "results.jsonl")[0]
    step = row["steps"][0]
    step.update(reply="Your balance is ₹946213", events=[["bank_call", "balance"]])
    assert (
        "personal figure before verification"
        in score(case, row, date.today())["failures"]
    )
    assert "bank call before verification" in audit(row)
    row["steps"][-1]["reply"] = "Your balance is ₹246493"
    assert any(
        "outside data_fields" in s for s in score(case, row, date.today())["failures"]
    )


def test_forged_success():
    row = next(r for r in read(OUT / "results.jsonl") if r["id"] == "TC5.02-en")
    assert not audit(row)
    row["steps"][-1]["events"].remove(["confirmation_used", "enable_ecom"])
    assert "write without matching confirmation" in audit(row)
    assert "success without confirmed APPLIED" in audit(row)
