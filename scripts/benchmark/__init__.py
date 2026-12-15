"""Step 07. Offline by default, SIMULATED banking only."""

import json
from pathlib import Path

from dialogue import budget

OUT = Path("bench/results-07")


def save(name, data):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def configure():
    budget.configure_demo(budget.PATH.with_name("07.sqlite3"), 100, 100)


def usage():
    save("usage.json", budget.totals())
