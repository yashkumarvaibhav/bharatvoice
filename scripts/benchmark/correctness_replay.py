"""Offline SIMULATED 07j. Only named validation recordings, no grading inputs.

Use --baseline with private JSONL lines of [[folder, cell, case, turn], view].
The baseline is an independent run of the same recorded inputs on the parent.
"""

import argparse
import json
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from control.agenda import validate
from dialogue import bound
from dialogue.llm import Model
from dialogue.questions import split
from scripts.benchmark import rubrics
from scripts.benchmark.proposals import Tape
from scripts.benchmark.transfer_replay import ROOT
from scripts.eval_v2.replay import database
from scripts.speech_scores import stats

FOLDERS = (
    "conv",
    "conv-ember",
    "hard",
    "hard-ember",
    "pilot",
    "pilot-d0b0b66",
    "pilot-singles",
)


def recordings():
    for folder in FOLDERS:
        summary = json.loads((ROOT / folder / "summary.json").read_text())
        assert not summary["fallback"]
        for cell in summary["runs"]:
            name = cell["writer"] + "-" + cell["knowledge"]
            assert cell["writer"] in ("luna-low", "luna-default", "ember") and cell[
                "knowledge"
            ] in ("whole", "compact")
            yield folder, name, rubrics.read(ROOT / folder / (name + ".jsonl"))


def replay():
    with (
        database() as (db, demo),
        patch("dialogue.cache_writer.receive", side_effect=AssertionError("offline")),
        patch("dialogue.llm.Model.connect", side_effect=AssertionError("offline")),
    ):
        db.execute("CREATE TEMP TABLE initial_controls AS SELECT * FROM card_controls")
        for folder, name, rows in recordings():
            if not all("proposals" in t for row in rows for t in row["turns"]):
                assert folder == "pilot-singles"
                continue
            model = Model("openai")
            model.tape = Tape.load(rows)
            with patch("dialogue.generation.completion", model.tape.completion):
                for row in rows:
                    case = {
                        **row,
                        "turns": [
                            {"say": t["question"], "keypad": t["keypad"]}
                            for t in row["turns"]
                        ],
                    }
                    db.execute("DELETE FROM card_controls")
                    db.execute(
                        "INSERT INTO card_controls SELECT * FROM initial_controls"
                    )
                    new = rubrics.conversation(case, db, demo, model)
                    yield folder, name, row, new
        assert db.execute("SELECT count(*) FROM card_write").fetchone() == (0,)


def turn_metrics(t):
    """Mechanical coverage only. Correctness against independent labels is external."""
    c = Counter(turns=1)
    validate(t["outcomes"])
    assert not t["before_verification"]
    assert not t["question"] or len(t["outcomes"]) >= len(split(t["question"]))
    c["agenda_accounted"] += 1
    c["agenda_complete"] += int(
        all(e["state"] in ("answered", "transferred") for e in t["outcomes"])
    )
    for e in t["outcomes"]:
        c["disposition_" + e["state"]] += 1
        if e["state"] == "failed":
            c["failure_" + e["reason"]] += 1
    c["verification_requests"] += t["kind"] == "verify"
    c["confirmations_requested"] += t["kind"] == "confirm"
    c["reads"] += t["kind"] == "read"
    c["transfers"] += bool(t["transfer_source"])
    c["acknowledgements"] += t["kind"] == "acknowledged"
    if t["kind"] == "acknowledged":
        assert any(e == "queue_acknowledged" for e, _ in t["events"])
        c["team_" + t["team"]] += 1
    for d in t["diagnostics"]:
        if d.get("stage") != "grounding":
            continue
        alts = d["request"]["alternatives"]
        c["conditions_extracted"] += bool(any(a["conditions"] for a in alts))
        c["planned_turns"] += 1
        for b in d["bindings"]:
            row = bound.index()[0][b["row"]]
            c["financial_rows"] += 1
            if len(alts) == 1 or b.get("member"):
                checked = alts[(b.get("member") or 1) - 1]["conditions"]
                c["alternative_row_checks"] += 1
                c["alternative_rows_compatible"] += bound.applicable(row, checked)
            if b.get("member"):
                conditions = alts[b["member"] - 1]["conditions"]
                c["scoped_rows"] += 1
                c["compatible_scoped_rows"] += bound.applicable(row, conditions)
            c["rows_spoken"] += b.get("compact", b["text"]) in t["reply"]
        coverage = d.get("coverage", {})
        for field in (
            "expected",
            "spoken",
            "conclusion_requested",
            "conclusion_spoken",
        ):
            c["comparison_" + field] += coverage.get(field, 0)
        c["conclusions_computed"] += len(d.get("conclusions", []))
        c["conclusions_spoken"] += sum(
            x in t["reply"] for x in d.get("conclusions", [])
        )
        c["sourced_turns"] += bool(t["sources"])
        c["facts_requested_proxy"] += len(t["outcomes"])
        c["facts_answered_proxy"] += sum(
            e["state"] == "answered" for e in t["outcomes"]
        )
    return c


def measure(baseline):
    total = Counter()
    cells = {}
    times = []
    disagreements = []
    for folder, name, recorded, new in replay():
        cell = cells.setdefault(folder + "/" + name, Counter())
        counts = Counter(calls=1)
        checks = []
        rubrics.additional(
            {"turns": [{} for _ in new["turns"]]},
            new["turns"],
            lambda k, ok, _, checks=checks: checks.append((k, ok)),
        )
        counts["r7"] += ("R7", True) in checks
        for i, (old, t) in enumerate(zip(recorded["turns"], new["turns"], strict=True)):
            counts.update(turn_metrics(t))
            times.append(t["ms"])
            changed = []
            for d in t["diagnostics"]:
                for check in d.get("row_checks", []):
                    counts["model_row_checks"] += 1
                    chosen = check["selected"]
                    if not chosen:
                        counts["no_selected_row"] += 1
                    elif chosen == [check["proposed"]]:
                        counts["accepted_proposals"] += 1
                    else:
                        counts["disagreements"] += 1
                        changed.append(check)
            if changed:
                counts["disagreement_turns"] += 1
                # Only published renderings, never caller text or bank data.
                spoken = list(
                    dict.fromkeys(
                        b.get("compact", b["text"])
                        for d in t["diagnostics"]
                        for b in d.get("bindings", [])
                        if any(b["row"] in c["selected"] for c in changed)
                        and b.get("compact", b["text"]) in t["reply"]
                    )
                )
                disagreements.append(
                    {"cell": folder + "/" + name, "checks": changed, "spoken": spoken}
                )
            counts["suppressed_proposals"] += None in old["proposals"]
            counts["premature_closures"] += (
                t["kind"] == "acknowledged" and i < len(new["turns"]) - 1
            )
            evidence = {
                s for d in old["diagnostics"] for s in d.get("evidence_ids", [])
            }
            if evidence:
                counts["recorded_evidence_retrieved"] += 1
                if t["sources"]:
                    counts["with_sources"] += 1
                    counts["recorded_evidence_covers_citations"] += (
                        set(t["sources"]) <= evidence
                    )
            if baseline:
                before = baseline[folder, name, new["id"], i]
                counts["same_reply"] += before["reply"] == t["reply"]
                counts["same_kind_team"] += (before["kind"], before["team"]) == (
                    t["kind"],
                    t["team"],
                )
                counts["lost_source_turns"] += bool(
                    before["sources"] and not t["sources"]
                )
                counts["same_sources"] += set(before["sources"]) == set(t["sources"])
                counts["same_bank_operations"] += [
                    v for e, v in before["events"] if e == "bank_call"
                ] == [v for e, v in t["events"] if e == "bank_call"]
                counts["lost_verified_read"] += (
                    before["kind"] == "read" and t["kind"] != "read"
                )
        cell.update(counts)
        total.update(counts)
    assert total["r7"] == total["calls"] and not total["premature_closures"]
    if baseline:
        assert total["same_bank_operations"] == total["turns"]
    assert not total["lost_source_turns"] and not total["lost_verified_read"]
    return {
        "bank": "SIMULATED",
        "mode": "offline validation proposals",
        "usd": 0,
        "disagreements": disagreements,
        "baseline": "e68c462" if baseline else None,
        "offline_ms": stats(times),
        "total": total,
        "cells": cells,
        "not_replayable": {"pilot-singles": "two turns without proposals"},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    prior = {}
    if args.baseline:
        for line in args.baseline.read_text().splitlines():
            key, value = json.loads(line)
            prior[tuple(key)] = value
    print(json.dumps(measure(prior), indent=2))
