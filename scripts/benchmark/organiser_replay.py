"""SIMULATED synthetic turn recordings. Replay through Conversation without providers."""

import json
import os
from contextlib import contextmanager
from threading import Lock, local
from unittest.mock import patch

from dialogue import budget
from dialogue.cache_writer import parse
from dialogue.grounding import Rejected
from dialogue.llm import Model
from scripts.benchmark.proposals import Tape


class Recording(Tape):
    """One turn per instance. Hedge workers share this object, never the next one."""

    def __init__(self):
        super().__init__()
        self.lock = Lock()
        self.worker = local()
        self.trials = {}
        self.denied = False

    def capture(self, raw):
        with self.lock:
            self.worker.index = len(self.attempts)
            super().capture(raw)

    def complete(self, original, model, stage, instruction, data, *args):
        # Record every raw completion through the existing privacy filter.
        # Separately mark the response that actually reached the checker.
        self.worker.index = None
        try:
            result = original(model, stage, instruction, data, *args)
        except budget.Limit:
            self.denied = True
            raise
        with self.lock:
            trial = self.trials.setdefault(bool(getattr(model, "backup", False)), [])
            trial.append(
                (data.get("answered_by"), self.worker.index, data.get("attempts", 1))
            )
        return result

    def export(self, samples):
        diag = next((s for s in reversed(samples) if s["stage"] == "grounding"), {})
        winner = diag.get("answered_by")
        with self.lock:
            # The race publishes only its winning trial's receipt. A slow
            # losing response must not replace the selected proposal.
            trial = next(
                (seq for seq in self.trials.values() if seq[0][0] is winner), []
            )
            if not trial and len(self.trials) == 1 and not diag.get("hedged"):
                trial = next(iter(self.trials.values()))
            return {
                "proposals": self.attempts.copy(),
                "selected": [
                    {"index": i, "attempts": n, "writer": receipt}
                    for receipt, i, n in trial
                ],
                "evidence_ids": diag.get("evidence_ids", []),
                "recovery_ids": diag.get("recovery_ids", []),
                "reservation_refused": self.denied
                or any(s.get("status") == "budget" for s in samples),
            }


@contextmanager
def recording():
    from dialogue import generation

    original = generation.completion

    def record(model, *args):
        return model.tape.complete(original, model, *args)

    with patch.object(generation, "completion", record):
        yield


class Playback:
    def __init__(self, records):
        self.records = records

    def begin(self, case):
        self.row = self.records[case["id"]]
        self.sequence = iter(self.row["selected"])

    def evidence(self, *args):
        return "SIMULATED", self.row["evidence_ids"]

    def recovery(self, *args):
        return "SIMULATED", self.row["recovery_ids"]

    def complete(self, model, stage, instruction, data, *args):
        entry = next(self.sequence, None)
        if not entry or entry["index"] is None:
            raise Rejected("no selected proposal")
        raw = self.row["proposals"][entry["index"]]
        if raw is None:
            raise Rejected("withheld proposal")
        data.update(attempts=entry["attempts"], answered_by=entry["writer"])
        return parse(raw, caller=data["caller"])

    @contextmanager
    def offline(self):
        def deny(*args, **kwargs):
            raise AssertionError("External access forbidden during replay")

        with (
            patch.dict(os.environ, {"CI": "1", "BV_HEDGE_SECONDS": "0"}),
            patch.object(Model, "connect", deny),
            patch.object(budget, "reserve", deny),
            patch("socket.socket.connect", deny),
            patch("dialogue.cache_writer.receive", deny),
            patch("dialogue.generation.completion", self.complete),
            patch("kb.compact.retrieve_compact", self.evidence),
            patch("kb.compact.recover_compact", self.recovery),
        ):
            yield


def replay(rows, source, output):
    """Recreate both attempts. No inherited grade, reservation or paid code path."""
    from scripts.benchmark.organiser_cases import (
        calls,
        capture,
        database,
        product_writer,
        read,
    )

    final = read(source)
    if {r["id"] for r in final} != {c["id"] for c in rows}:
        raise ValueError("Fixture and recording differ")
    model = product_writer(None)
    differences = []
    attempts = 0
    try:
        with database() as (db, demo), output.open("w") as stream:
            db.execute("CREATE TEMP TABLE initial AS SELECT * FROM card_controls")
            for name, records in (
                ("first", {r["id"]: r.get("first", r) for r in final}),
                ("retry", {r["id"]: r for r in final if "first" in r}),
            ):
                playback = Playback(records)
                with playback.offline():
                    for batch in calls(rows).values():
                        if batch[0]["id"] not in records:
                            continue
                        db.execute("DELETE FROM card_controls")
                        db.execute("INSERT INTO card_controls SELECT * FROM initial")
                        for row in capture(db, demo, model, batch, playback=playback):
                            attempts += 1
                            if row["steps"] != records[row["id"]]["steps"]:
                                differences.append([name, row["id"]])
                            print(
                                json.dumps(row | {"attempt": name}, ensure_ascii=False),
                                file=stream,
                            )
    finally:
        model.close()
    return {"bank": "SIMULATED", "attempts": attempts, "differences": differences}
