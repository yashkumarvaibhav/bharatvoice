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


def test_fix2_limit_and_exclusions():
    import sqlite3
    from contextlib import closing

    import pytest

    from dialogue.budget import Limit
    from scripts.benchmark.organiser_cases import FIX2, fix_limit, writer_ledger

    assert {writer_ledger(FIX2 / p) for p in ("organiser", "holdout1", "holdout2")} == {
        FIX2 / "shared.sqlite3"
    }
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE charges(provider,stage,cost)")
        db.executemany(
            "INSERT INTO charges VALUES(?,?,?)",
            [
                ("meta", "judge", 24000000),
                ("meta", "writer", 55999999),
                ("openai", "writer", 99999999),
            ],
        )
        for provider in ("openai", "meta"):
            fix_limit(db, provider, 1, 10, fix2=True)
            with pytest.raises(Limit):
                fix_limit(db, provider, 2, 10, fix2=True)
    summary = aggregate(
        [
            {
                "unevaluated": "reservation refused",
                "id": "empty",
                "language": "hi",
                "group": "test",
            }
        ]
    )
    assert summary["n"] == 0 and summary["unevaluated"] == ["empty"]


def test_record_and_replay_languages(db, simulation, monkeypatch, tmp_path):
    from contextlib import nullcontext

    from dialogue import budget, cache_writer
    from scripts.benchmark import organiser_cases as bench
    from scripts.benchmark.organiser_replay import recording, replay

    rows = []
    for lang, text in zip(
        ("en", "hi", "hinglish"),
        ("What is the locker fee?", "लॉकर का शुल्क क्या है?", "Locker ka charge kya hai?"),
        strict=True,
    ):
        rows.append(
            {
                "id": lang,
                "language": lang,
                "text": text,
                "group": "test",
                "journey": "info",
            }
        )
    monkeypatch.setattr(bench, "database", lambda: nullcontext((db, simulation[1][0])))
    monkeypatch.setattr(
        "kb.compact.retrieve_compact", lambda *a: ("SIMULATED", ["mf-p14"])
    )
    monkeypatch.setattr(budget, "reserve", lambda *a: 1)
    monkeypatch.setattr(budget, "settle", lambda *a, **k: 1)
    monkeypatch.setenv("BV_HEDGE_SECONDS", "0")
    monkeypatch.setenv("META_MODEL_API_KEY", "simulated")
    model = bench.product_writer(None)
    records = []
    try:
        with recording():
            for case in rows:
                raw = json.dumps(
                    {
                        "parts": [
                            {
                                "question": case["text"].casefold(),
                                "type": "not_in_kb",
                                "team": "Accounts & Deposits",
                            }
                        ]
                    }
                )
                replies = iter(["bad json", raw])
                monkeypatch.setattr(
                    cache_writer,
                    "receive",
                    lambda *a, replies=replies: (
                        next(replies),
                        {"prompt_tokens": 2, "completion_tokens": 1},
                    ),
                )
                (row,) = bench.capture(db, simulation[1][0], model, [case], record=True)
                assert row["proposals"] == ["bad json", raw]
                assert row["selected"][0]["index"] == 1
                records.append(row)
    finally:
        model.close()
    records[0] = records[0] | {"first": records[0]}
    source = tmp_path / "data.jsonl"
    source.write_text("".join(json.dumps(r) + "\n" for r in records))
    result = replay(rows, source, tmp_path / "free.jsonl")
    assert result == {"bank": "SIMULATED", "attempts": 4, "differences": []}


def test_capture_uses_call_date_and_checks_combined_cancellation(
    db, simulation, monkeypatch
):
    import pytest

    from dialogue.llm import Model
    from scripts.benchmark.organiser_cases import capture, captured_date

    def unexpected(*args, **kwargs):
        pytest.fail("Banking replay attempted a provider call")

    monkeypatch.setattr(Model, "connect", unexpected)
    monkeypatch.setattr("dialogue.generation.propose", unexpected)
    model = Model("openai")
    try:
        for case in read(FIXTURE):
            if case["id"].split("-")[0] not in {"MTC.02", "TC4.07", "TC6.04"}:
                continue
            monkeypatch.setenv("BV_AS_OF", "2026-12-31")
            (row,) = capture(db, simulation[1][0], model, [case])
            monkeypatch.setenv("BV_AS_OF", "2026-12-19")
            today = captured_date([row])
            assert today == date(2026, 12, 31)
            assert score(case, row.copy(), today)["passed"]
            if case["intent"] == "large_transactions":
                assert (
                    "transaction does not match request"
                    in score(case, row.copy(), date(2026, 12, 19))["failures"]
                )
            if case["id"].startswith("MTC.02"):
                step = row["steps"][-1]
                for mutation in [
                    {"reply": "Block request cancelled."},
                    {"reply": "Debit or credit card?"},
                    {"events": []},
                    {
                        "events": [
                            *step["events"],
                            ["confirmation_used", "temporary_block"],
                        ]
                    },
                ]:
                    bad = row | {"steps": [step | mutation]}
                    assert not score(case, bad, today)["passed"]
        with pytest.raises(ValueError, match="Mixed business dates"):
            captured_date([row, row | {"business_date": "2026-12-19"}])
        assert captured_date([{}]) is None
    finally:
        model.close()
