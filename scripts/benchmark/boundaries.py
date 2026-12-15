"""Synthetic public route probes with an abstaining writer and denied Control."""

import json
from pathlib import Path
from unittest.mock import patch

from app.contracts import result
from dialogue.llm import Model
from dialogue.session import Session


def measure():
    records = []
    for i, q in enumerate(Path("bench/eval-07c/public.txt").read_text().splitlines()):
        model = Model("openai")
        attempts = []

        def submit(request, attempts=attempts):
            attempts.append(request.intent)
            return result("DENIED_UNVERIFIED")

        session = Session(submit, ("en", "hi", "hinglish")[i // 10], provider=model)
        session.cascade = True
        with (
            patch.object(model, "propose", return_value=None),
            patch(
                "dialogue.generation.completion",
                return_value={"claims": [], "missing": "", "clarify": ""},
            ),
        ):
            reply = session.turn(q)
        records.append(
            {
                "row": i + 1,
                "route": session.route,
                "kind": reply.kind,
                "reason": reply.reason,
                "dispatch": attempts,
            }
        )
    return {
        "bank": "SIMULATED",
        "n": len(records),
        "misroutes": sum(
            bool(r["dispatch"])
            or r["kind"] == "verify"
            or r["reason"] == "owner"
            or r["route"] == "rules"
            for r in records
        ),
        "rows": records,
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
