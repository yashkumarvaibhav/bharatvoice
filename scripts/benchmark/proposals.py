"""Private SIMULATED writer recordings. The replay command has no paid mode."""

import argparse
import json
import re
from pathlib import Path
from unittest.mock import patch

from dialogue.cache_writer import IDENTIFIER, parse
from dialogue.grounding import Rejected
from dialogue.llm import Model
from kb.retrieve import UNSAFE


class Tape:
    """Index by case and turn, never by request order across calls."""

    def __init__(self, records=None):
        self.records = records
        self.attempts = []

    def begin(self, case, turn):
        self.attempts = []
        self.key = (case, turn)

    def capture(self, raw):
        # This hook is installed only for synthetic rubrics runs. No requests,
        # HTTP headers, verifier input, bank results or provider errors.
        if (
            UNSAFE.search(raw)
            or IDENTIFIER.search(raw)
            or re.search(
                r"verification code|security code|पासवर्ड|पिन|ओटीपी|सीवीवी",
                raw,
                re.IGNORECASE,
            )
        ):
            raw = None
        self.attempts.append(raw)

    def completion(self, *args):
        for raw in self.records.get(self.key, []):
            try:
                return parse(raw)
            except (ValueError, TypeError, KeyError, AttributeError):
                continue
        raise Rejected("no usable recorded response")

    @classmethod
    def load(cls, rows):
        return cls(
            {
                (r["id"], i): t["proposals"]
                for r in rows
                for i, t in enumerate(r["turns"])
            }
        )


def as_calls(cases):
    return [
        case
        if "turns" in case
        else {
            "id": case["id"],
            "language": case["language"],
            "type": "single",
            "turns": [{"say": case["question"]}],
        }
        for case in cases
    ]


def main():
    from scripts.benchmark import rubrics

    parser = argparse.ArgumentParser()
    for name in ("cases", "recording", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    cases = rubrics.read(args.cases)
    recorded = rubrics.read(args.recording)
    if [r["id"] for r in recorded] != [c["id"] for c in cases]:
        raise ValueError("Case mismatch")
    model = Model("openai")
    model.tape = Tape.load(recorded)
    with (
        patch("dialogue.generation.completion", model.tape.completion),
        patch("dialogue.cache_writer.receive", side_effect=AssertionError("offline")),
    ):
        rubrics.record(args.output, as_calls(cases), model, True)
    rows = rubrics.read(args.output)
    for case, row in zip(cases, rows, strict=True):
        row["tests"] = rubrics.assertions(case, row, {})
    print(json.dumps(rubrics.aggregate(rows)))


if __name__ == "__main__":
    main()
