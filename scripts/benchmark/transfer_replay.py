"""Offline SIMULATED transfer regression on the 07h validation recordings only."""

import json
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from control.agenda import validate
from dialogue.llm import Model
from dialogue.planner import READS
from scripts.benchmark import probe_validation as validation
from scripts.benchmark import rubrics
from scripts.benchmark.proposals import Tape
from scripts.eval_v2.replay import database

ROOT = Path("../logs/eval-compare07h")


def audit(case, old, new):
    totals = Counter(calls=1)
    for i, (expected, original, turn) in enumerate(
        zip(case["turns"], old["turns"], new["turns"], strict=True)
    ):
        assert (
            original["question"] == turn["question"]
            and original["keypad"] == turn["keypad"]
        )
        validate(turn["outcomes"])
        assert not turn["before_verification"]
        totals["turns"] += 1
        totals["suppressed"] += int(None in original["proposals"])
        totals["outcomes"] += len(turn["outcomes"])
        totals["newly_reached"] += int(
            not original["proposals"]
            and original["kind"] == "acknowledged"
            and not expected.get("keypad")
            and turn["kind"] == "read"
        )
        totals["scripted_transfers"] += int(
            any("transfer" in e for e in expected["expect"])
        )
        if turn["kind"] == "acknowledged":
            remaining = case["turns"][i:]
            pending = any(
                "personal_answer" in e
                or "answer" in e
                or "verify" in e
                or "confirm_action" in e
                for event in remaining[1:]
                for e in event["expect"]
            )
            current = expected["expect"]
            assert not pending and not any(
                "verify" in e or "confirm_action" in e for e in current
            ), (case["id"], i)
            required = sum("personal_answer" in e or "answer" in e for e in current)
            assert (
                sum(e["state"] == "answered" for e in turn["outcomes"]) >= required
            ), (case["id"], i)
            if any("personal_answer" in e for e in current):
                events = [event for event, _ in turn["events"]]
                assert turn["verified"] and events.index("bank_call") < events.index(
                    "queue_acknowledged"
                )
                totals["read_before_ack"] += 1
            if target := next(
                (e["transfer"] for e in current if "transfer" in e), None
            ):
                totals["expected_team_ack"] += 1
                totals["matched_team_ack"] += int(target == turn["team"])
                if target != turn["team"]:
                    totals[f"expected {target} received {turn['team']}"] += 1
        if not expected.get("keypad") and any(
            "personal_answer" in e for e in expected["expect"]
        ):
            totals["read_followups"] += 1
            fields = [
                detail for event, detail in turn["events"] if event == "bank_call"
            ]
            assert len(fields) == 1 and fields[0] in READS.values()
            totals["read_" + fields[0]] += 1
            assert sum(t["kind"] == "verify" for t in new["turns"][: i + 1]) == 1
            assert not any(e["state"] == "transferred" for e in turn["outcomes"])
            totals["read_completed"] += int(
                turn["kind"] == "read"
                and turn["verified"]
                and any(event == "bank_call" for event, _ in turn["events"])
            )
        if any(
            event == "bank_call" and detail in {"temporary_block", "permanent_block"}
            for event, detail in turn["events"]
        ):
            assert expected.get("keypad") == "confirm_ok"
    if any(t.get("keypad") == "cancel" for t in case["turns"]):
        assert not any(t["kind"] == "applied" for t in new["turns"])
    for which, row in (("before", old), ("after", new)):
        for test in rubrics.assertions(case, row, {}):
            if test["rubric"] == "R7":
                totals["r7_" + which] += int(test["pass"])
    return totals


def replay(db, demo, folder, name):
    dataset = "conv" if folder.startswith("conv") else "hard"
    allowed = {
        c["id"]: c for c in rubrics.read(Path("../logs") / validation.FILES[dataset])
    }
    original = rubrics.read(ROOT / folder / (name + ".jsonl"))
    model = Model("openai")
    model.tape = Tape.load(original)
    counts = Counter()
    with patch("dialogue.generation.completion", model.tape.completion):
        for row in original:
            case = allowed[row["id"]]
            db.execute("DELETE FROM card_controls")
            db.execute("INSERT INTO card_controls SELECT * FROM initial_controls")
            new = rubrics.conversation(case, db, demo, model)
            counts.update(audit(case, row, new))
    return counts


def main():
    results = {}
    with (
        database() as (db, demo),
        patch("dialogue.cache_writer.receive", side_effect=AssertionError("offline")),
        patch("dialogue.llm.Model.connect", side_effect=AssertionError("offline")),
    ):
        db.execute("CREATE TEMP TABLE initial_controls AS SELECT * FROM card_controls")
        for folder in ("conv", "conv-ember", "hard", "hard-ember", "pilot"):
            summary = json.loads((ROOT / folder / "summary.json").read_text())
            assert not summary["fallback"]
            for cell in summary["runs"]:
                name = cell["writer"] + "-" + cell["knowledge"]
                results[folder + "/" + name] = replay(db, demo, folder, name)
        assert db.execute("SELECT count(*) FROM card_write").fetchone() == (0,)
    total = sum(results.values(), Counter())
    print(
        json.dumps(
            {"bank": "SIMULATED", "total": total, "recordings": results}, indent=2
        )
    )
    assert total["calls"] == total["r7_after"]
    assert total["read_completed"] == total["read_followups"]


if __name__ == "__main__":
    main()
