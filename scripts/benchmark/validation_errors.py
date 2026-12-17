"""Measure both offline SIMULATED routes using the same 07h responses on each build."""

import hashlib
import json
from collections import Counter
from unittest.mock import patch

from scripts.benchmark import correctness_replay as tapes
from scripts.benchmark import query_replay as route


def measure():
    recorded = Counter()
    digest = hashlib.sha256()
    for folder, cell, rows in tapes.recordings():
        for row in rows:
            for turn in row["turns"]:
                for proposal in turn.get("proposals", []):
                    recorded["present" if proposal else "suppressed"] += 1
                    digest.update(
                        json.dumps(
                            [folder, cell, row["id"], proposal], ensure_ascii=False
                        ).encode()
                    )
    mode = None
    writer = route.evaluation_writer

    def select(name, *args):
        nonlocal mode
        mode = name
        return writer(name, *args)

    errors = {m: Counter() for m in ("comparison", "product")}
    attempts = {m: Counter() for m in errors}
    seen = Counter()
    annotate = route.annotate

    def observe(turn, *args):
        annotate(turn, *args)
        for d in turn["diagnostics"]:
            if d["stage"] == "writer":
                attempts[mode][str(d["status"])] += 1
                if d.get("query_error"):
                    errors[mode][d["query_error"]] += 1

    receive = route.Transport.receive

    def track(self, *args):
        response = receive(self, *args)
        seen[mode] += 1
        return response

    with (
        patch.object(route, "evaluation_writer", select),
        patch.object(route, "annotate", observe),
        patch.object(route.Transport, "receive", track),
    ):
        data = route.replay()
    return {
        "bank": "SIMULATED",
        "tape_sha256": digest.hexdigest(),
        "recordings": recorded,
        "pilot_missing": data["missing_proposals"],
        "delivered": seen,
        "attempts_both_modes": attempts,
        "query_error_both_modes": errors,
        "modes": {k: v["total"] for k, v in data["modes"].items()},
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
