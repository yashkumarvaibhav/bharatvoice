"""One separate D-060 ledger and private checkpoints. Text only."""

import json
from pathlib import Path

from dialogue import budget

OUT = Path("bench/results-07c/d060")
SCRATCH = Path("/tmp/bvd060")


def configure():
    budget.configure_demo(budget.PATH.with_name("07c-d060.sqlite3"), 300, 300)
    SCRATCH.mkdir(mode=0o700, exist_ok=True)
    OUT.mkdir(exist_ok=True, parents=True)


def usage():
    (OUT / "usage.json").write_text(json.dumps(budget.totals(), indent=2) + "\n")
