"""Separate, persistent D-054 cap, shared by local speech and synthetic text."""

import json
from pathlib import Path

from dialogue import budget

OUT = Path("bench/results-07b/fix")


def configure():
    budget.configure_demo(budget.PATH.with_name("07b-fix.sqlite3"), 100, 100)


def usage():
    configure()
    OUT.mkdir(exist_ok=True, parents=True)
    (OUT / "usage.json").write_text(json.dumps(budget.totals(), indent=2) + "\n")


if __name__ == "__main__":
    usage()
