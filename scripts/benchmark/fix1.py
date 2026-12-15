"""D-058. Only orchestrator-provided validation paths are accepted by this harness."""

import json
from pathlib import Path

from dialogue import budget

OUT = Path("bench/results-07c/fix1")
VAL = Path("../logs/eval-v5/val")
SCRATCH = Path("/tmp/bvfix1")


def configure():
    budget.configure_demo(budget.PATH.with_name("07c-fix1.sqlite3"), 150, 150)
    SCRATCH.mkdir(mode=0o700, exist_ok=True)
    OUT.mkdir(exist_ok=True, parents=True)


def cases():
    return [json.loads(s) for s in (VAL / "val-90.jsonl").read_text().splitlines()]


def usage():
    (OUT / "usage.json").write_text(json.dumps(budget.totals(), indent=2) + "\n")
