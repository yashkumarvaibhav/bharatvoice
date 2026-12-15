"""Aggregate private validation replays. Never export question content or drafts."""

import argparse
import json
from collections import Counter

from dialogue.writer import PRICES
from scripts.benchmark.fix1 import OUT, SCRATCH
from scripts.benchmark.validation import summary


def score(name):
    suffix = "-candidate" if name == "candidate" else ""
    reviewed = json.loads((OUT / ("review" + suffix + ".json")).read_text())
    rows = json.loads((SCRATCH / f"{name}.replay").read_text())
    for row in rows:
        row.pop("text")
        if row["grade"] is None:
            draft = json.loads(
                (SCRATCH / (row["id"] + suffix + ".review")).read_text()
            )[name if not suffix else "candidate"]
            row["automatic"] = draft["label"]
            row["grade"] = reviewed.get(row["id"], {}).get(name, row["automatic"])
    stats = summary(rows)
    stats["languages"] = {}
    for lang in ("en", "hi", "hinglish"):
        subset = [r for r in rows if r["language"] == lang]
        group = [r for r in subset if r["category"] == "answerable"]
        stats["languages"][lang] = {
            "answerable": dict(Counter(r["grade"] for r in group)),
            "ranked": sum(r["ranked"] for r in group),
            "visible": sum(r["visible"] for r in group),
            "all": dict(Counter(r["grade"] for r in subset)),
        }
    return stats | {"rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", action="store_true")
    args = parser.parse_args()
    result = {m: score(m) for m in (["candidate"] if args.candidate else PRICES)}
    print(json.dumps(result, indent=2))
