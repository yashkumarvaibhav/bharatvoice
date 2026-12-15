"""One persistent 07c ledger across synthetic text, embeddings and demo speech."""

import json
from pathlib import Path

from dialogue import budget

OUT = Path("bench/results-07c")


def configure():
    budget.configure_demo(budget.PATH.with_name("07c.sqlite3"), 150, 150)


def usage():
    configure()
    OUT.mkdir(exist_ok=True, parents=True)
    (OUT / "usage.json").write_text(json.dumps(budget.totals(), indent=2) + "\n")


if __name__ == "__main__":
    usage()
