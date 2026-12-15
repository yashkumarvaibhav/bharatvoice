"""Offline checks on the published SIMULATED development receipts."""

import json

from scripts.benchmark.packing import DEV, measure
from scripts.benchmark.products import read
from scripts.benchmark.report_07c import load, summary
from scripts.speech_scores import stats


def test_scorecard_reproduces():
    data = summary()
    assert data == load("summary")
    assert 0 < data["reserved_nanodollars"] <= 1_500_000_000
    assert data["audio"]["writes"] == 0
    assert data["checker"]["historical_rejected"] == 18
    assert data["routing"]["misroutes"] == 0
    assert data["text"]["total"]["private_route"] == 0
    assert data["text"]["manifest_count"] == 33
    for lang, counts in data["text"]["language"].items():
        rows = [r for r in load("development")["rows"] if r["language"] == lang]
        assert len(rows) == counts["n"] == 12
        for metric in (
            "private_route",
            "answered_with_evidence",
            "correct_abstention",
            "wrong_fact",
            "wrong_evidence",
        ):
            assert sum(r[metric] for r in rows) == counts[metric]


def test_candidate_speech_classification():
    data = load("candidate")
    cases = {r["id"]: r for r in read(DEV)}
    menu = {
        r["anchor"]: r
        for r in json.loads(DEV.with_name("public-manifest.json").read_text())["facts"]
    }
    for row, trace in zip(data["rows"], data["profiles"], strict=True):
        key = row["id"]
        gold = (
            cases[key]["passages"]
            if key in cases
            else [p["id"] for p in menu[key]["sources"]]
        )
        assert row["exact_evidence"] == (set(row["passages"]) == set(gold))
        assert row["cached"] == ("public_audio" in trace)
        if "opening_used" in trace:
            assert (
                trace["opening_verified"]
                <= trace["opening_start"]
                <= trace["opening_used"]
                <= trace["sent"]
            )
    assert stats([r["first_ms"] for r in data["rows"]]) == data["meaningful_ms"]


def test_previous_pack_receipts_and_current_pack_integrity():
    # New ranker deliberately changes ordering. Verify the prior published
    # IDs against the pinned corpus, and exercise the new production pack.
    from dialogue.answers import approved_passages

    for saved, live in zip(
        load("final-packing")["rows"], measure()["rows"], strict=True
    ):
        assert saved["id"] == live["id"]
        for pack in (saved["packed"], live["packed"]):
            assert (
                len(pack) == len(set(pack)) and set(pack) <= approved_passages().keys()
            )
