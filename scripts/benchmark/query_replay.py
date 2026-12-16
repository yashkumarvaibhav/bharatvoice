"""Offline paired replay. Only recorded validation completions, no generation or grading."""

import argparse
import json
import os
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from control.agenda import validate
from dialogue import budget, cache_writer
from scripts.benchmark import rubrics
from scripts.benchmark.compare_writers import annotate, evaluation_writer
from scripts.benchmark.correctness_replay import recordings
from scripts.benchmark.proposals import Tape
from scripts.eval_v2.replay import database


class Transport(Tape):
    def begin(self, case, turn):
        super().begin(case, turn)
        self.responses = iter(self.records[self.key])

    def receive(self, *args):
        response = next(self.responses, None)
        if not response:
            raise TimeoutError("no recording")
        return response, {}


def replay(baseline=None):
    prior = {}
    if baseline:
        for line in baseline.read_text().splitlines():
            key, turn = json.loads(line)
            prior[tuple(key)] = turn
    report = {
        "bank": "SIMULATED",
        "usd": 0,
        "missing_proposals": 0,
        "modes": {},
        "columns": [
            "folder",
            "recorded_cell",
            "case_index",
            "turn_index",
            "kind",
            "mock_provider",
            "recovery",
            "recovery_failure",
            "fallback_reason",
            "query_required",
            "changed_from_parent",
        ],
        "transport": "Fixed 07h replies on mocked Luna low compact routes. Missing recordings time out. No inference or query embeddings.",
    }
    with (
        database() as (db, demo),
        patch.dict(
            os.environ,
            {"CI": "true", "META_MODEL_API_KEY": "mock", "BV_STRUCTURED_QUERIES": "1"},
        ),
        patch.object(budget, "reserve", return_value=1),
        patch.object(cache_writer, "client_for", side_effect=RuntimeError("offline")),
    ):
        db.execute("CREATE TEMP TABLE initial_controls AS SELECT * FROM card_controls")
        for mode in ("comparison", "product"):
            total = Counter()
            records = []
            for folder, name, rows in recordings():
                if not all("proposals" in t for r in rows for t in r["turns"]):
                    assert folder == "pilot-singles"
                    if mode == "comparison":
                        report["missing_proposals"] += sum(
                            len(r["turns"]) for r in rows
                        )
                    continue
                model = evaluation_writer(
                    mode, "luna-low", "compact", os.environ["BV_KB_DSN"], 6.8
                )
                model.tape = Transport.load(rows)
                try:
                    with patch.object(cache_writer, "receive", model.tape.receive):
                        for case_index, r in enumerate(rows):
                            db.execute("DELETE FROM card_controls")
                            db.execute(
                                "INSERT INTO card_controls SELECT * FROM initial_controls"
                            )
                            case = r | {
                                "turns": [
                                    {"say": t["question"], "keypad": t["keypad"]}
                                    for t in r["turns"]
                                ]
                            }
                            call = rubrics.conversation(case, db, demo, model)
                            total["calls"] += 1
                            tests = []
                            rubrics.additional(
                                case,
                                call["turns"],
                                lambda k, ok, _, tests=tests: tests.append((k, ok)),
                            )
                            total["r7"] += ("R7", True) in tests
                            for i, t in enumerate(call["turns"]):
                                validate(t["outcomes"])
                                assert not t["before_verification"]
                                annotate(t, "luna-low", "compact")
                                diag = t["diagnostics"]
                                legacy = any(
                                    "query_required" in d.get("rejections", [])
                                    for d in diag
                                )
                                total.update(
                                    turns=1,
                                    legacy_rejected=legacy,
                                    early_close=t["kind"] == "acknowledged"
                                    and i + 1 < len(case["turns"]),
                                    fallback=bool(t["fallback_reason"]),
                                    recovery=bool(t["recovery"]),
                                    recovery_failures=bool(t["recovery_failure"]),
                                )
                                total["kind_" + t["kind"]] += 1
                                total["provider_" + str(t["provider"])] += 1

                                changed = None
                                if baseline:
                                    before = prior[folder, name, r["id"], i]
                                    changed = before["reply"] != t["reply"]
                                    total["changed_reply"] += changed
                                    total["changed_kind"] += before["kind"] != t["kind"]
                                    total["changed_sources"] += set(
                                        before["sources"]
                                    ) != set(t["sources"])
                                    total["changed_team"] += before["team"] != t["team"]
                                    assert [
                                        x
                                        for e, x in before["events"]
                                        if e == "bank_call"
                                    ] == [x for e, x in t["events"] if e == "bank_call"]
                                records.append(
                                    [
                                        folder,
                                        name,
                                        case_index,
                                        i,
                                        t["kind"],
                                        t["provider"],
                                        t["recovery"],
                                        t["recovery_failure"],
                                        t["fallback_reason"],
                                        legacy,
                                        changed,
                                    ]
                                )
                finally:
                    model.close()
            assert total["r7"] == total["calls"] and not total["early_close"]
            if mode == "comparison":
                assert not total["fallback"] and not total["recovery"]
            report["modes"][mode] = {"total": total, "records": records}
        assert db.execute("SELECT count(*) FROM card_write").fetchone() == (0,)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path)
    print(json.dumps(replay(parser.parse_args().baseline)))
