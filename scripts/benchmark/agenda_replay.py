"""Check SIMULATED turn accounting using only 07g validation tapes, without network."""

import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from control.agenda import validate
from dialogue.llm import Model
from dialogue.questions import split
from scripts.benchmark import probe_validation as validation
from scripts.benchmark import rubrics
from scripts.benchmark.proposals import Tape, as_calls


def exercise(name, filename):
    cases = as_calls(rubrics.read(Path("../logs") / filename))
    recordings = rubrics.read(validation.PRIVATE / (name + ".jsonl"))
    model = Model("openai")
    model.tape = Tape.load(recordings)
    counts = Counter()
    with (
        TemporaryDirectory() as directory,
        patch("dialogue.generation.completion", model.tape.completion),
        patch("dialogue.cache_writer.receive", side_effect=AssertionError("offline")),
        patch("dialogue.llm.Model.connect", side_effect=AssertionError("offline")),
    ):
        path = Path(directory) / "agenda.jsonl"
        rubrics.record(path, cases, model, True)
        for case, original, row in zip(
            cases, recordings, rubrics.read(path), strict=True
        ):
            assert case["id"] == original["id"] == row["id"]
            counts["calls"] += 1
            for event, tape, view in zip(
                case["turns"], original["turns"], row["turns"], strict=True
            ):
                outcomes = view["outcomes"]
                validate(outcomes)
                assert not view["before_verification"]
                if not event.get("keypad"):
                    assert len(outcomes) >= len(split(event["say"])), (
                        name,
                        case["id"],
                        view["kind"],
                    )
                counts["turns"] += 1
                counts["suppressed"] += int(None in tape["proposals"])
                counts["outcomes"] += len(outcomes)
                counts.update(o["state"] for o in outcomes)
                counts.update(
                    "failure_" + o["reason"] for o in outcomes if o["state"] == "failed"
                )
    return counts


def main():
    checks = {k: exercise(k, v) for k, v in validation.FILES.items()}
    print(
        json.dumps(
            {"bank": "SIMULATED", **checks, "total": sum(checks.values(), Counter())},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
