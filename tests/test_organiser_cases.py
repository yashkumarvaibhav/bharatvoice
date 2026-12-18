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


def test_fix1_frozen_calls():
    from hashlib import sha256

    path = FIXTURE.with_name("holdout_11a2.jsonl")
    assert (
        sha256(path.read_bytes()).hexdigest()
        == "3899a02e75afc90e75f0b0acf05017cecf06da4dfc109c249725786e34f600ac"
    )
    rows = read(path)
    assert len({r["id"] for r in rows}) == 36
    assert Counter(r["language"] for r in rows) == {"en": 12, "hi": 12, "hinglish": 12}
    assert Counter(map(len, calls(rows).values())) == {1: 30, 2: 3}
    assert all(r.keys() == read(FIXTURE)[0].keys() for r in rows)


def test_shared_fix1_reservations():
    import sqlite3
    from contextlib import closing

    import pytest

    from dialogue.budget import Limit
    from scripts.benchmark.organiser_cases import FIX1, fix_limit, writer_ledger

    assert {writer_ledger(FIX1 / p) for p in ("organiser", "holdout1", "holdout2")} == {
        FIX1 / "shared.sqlite3"
    }
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE charges(provider,stage,cost)")
        db.executemany(
            "INSERT INTO charges VALUES(?,?,?)",
            [
                ("meta", "judge", 12000000),
                ("meta", "writer", 48000000),
                ("openai", "writer", 79999999),
            ],
        )
        with pytest.raises(Limit):
            fix_limit(db, "meta", 1)
        fix_limit(db, "openai", 1)
        with pytest.raises(Limit):
            fix_limit(db, "openai", 2)


def test_ungraded_is_never_an_implicit_pass(monkeypatch):
    from scripts.benchmark import organiser_cases as bench

    def denied(*args):
        raise bench.budget.Limit

    monkeypatch.setattr(bench, "judge", denied)
    case = next(c for c in read(FIXTURE) if c["journey"] == "info")
    row = next(r for r in read(OUT / "results.jsonl") if r["id"] == case["id"])
    row.pop("judge")
    row.update(bench.bounded_grade(case, row))
    assert row["ungraded"] == "reservation refused"
    assert not score(case, row, date.today())["passed"]
    assert "Ember ungraded — reservation refused" in row["failures"]
