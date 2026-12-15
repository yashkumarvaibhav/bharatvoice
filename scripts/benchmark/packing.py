"""Measure the production retriever independently of routing and composition."""

import json
from pathlib import Path
from time import perf_counter

from kb.pack import pack
from kb.retrieve import retrieve
from scripts.benchmark.products import read

DEV = Path("bench/eval-07c/development.jsonl")


def measure(rank=retrieve):
    results = []
    for row in read(DEV):
        if not row["supported"]:
            continue
        start = perf_counter()
        q = row["question"]
        ranked = rank(q, limit=35)
        packed = pack(q, ranked)
        ms = round((perf_counter() - start) * 1000, 2)
        ids = [p["id"] for p in ranked]
        final = [p["id"] for p in packed]
        required = set(row["passages"])
        results.append(
            {
                "id": row["id"],
                "ranked": ids,
                "packed": final,
                "ms": ms,
                "any35": bool(required.intersection(ids)),
                "all35": required <= set(ids),
                "sufficient": required <= set(final),
                "multi": len(required) > 1,
            }
        )
    return {
        "bank": "SIMULATED",
        "n": len(results),
        **{
            k: sum(r[k] for r in results)
            for k in ("any35", "all35", "sufficient", "multi")
        },
        "rows": results,
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
