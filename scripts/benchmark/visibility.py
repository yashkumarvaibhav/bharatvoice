"""Offline validation bundle recall. Labels are used only after ranking."""

import json
from collections import defaultdict

import numpy as np

from kb.pack import evidence, pack
from kb.retrieve import retrieve
from scripts.benchmark.fix1 import SCRATCH, VAL, cases


def complete(q, ids):
    return any(
        bool(bundle) and set(bundle) <= set(ids)
        for bundle in [q["passages"], *q["alt_passages"]]
    )


def measure():
    previous = {
        r["id"]: r
        for r in map(
            json.loads, (VAL / "val-07c-results.jsonl").read_text().splitlines()
        )
    }
    groups = defaultdict(list)
    with np.load(SCRATCH / "validation.npz") as vectors:
        for q in cases():
            if q["category"] != "answerable":
                continue
            key = q["id"]
            old = next(
                (
                    s
                    for s in previous[key]["diagnostics"]
                    if s.get("stage") == "grounding"
                ),
                {},
            )
            lexical = retrieve(q["question"], limit=35)
            ranked = retrieve(q["question"], limit=35, vector=vectors[key])
            shown = [evidence(p)[0] for p in pack(q["question"], ranked)]
            groups[q["language"]].append(
                {
                    "id": key,
                    "old_ranked": complete(q, old.get("ranked", [])),
                    "old_shown": complete(q, old.get("shown", [])),
                    "lexical": complete(q, [p["id"] for p in lexical]),
                    "ranked": complete(q, [p["id"] for p in ranked]),
                    "shown": complete(q, shown),
                }
            )
    return {
        k: {f: sum(r[f] for r in rows) for f in rows[0] if f != "id"}
        | {"n": len(rows), "rows": rows}
        for k, rows in groups.items()
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
