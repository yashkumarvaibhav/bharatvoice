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


# The existing hosted app has a persistent 50-cent lifetime fuse. Reserve
# its entire remaining exposure in the step ledger before opening the window.
HOST_BASE = 277_060_098
HOST_BOUND = 500_000_000 - HOST_BASE


def hold_host():
    configure()
    if any(r[1] == "internet" for r in budget.totals()):
        raise RuntimeError("Already reserved")
    budget.reserve("openai", "internet", HOST_BOUND)
    usage()


def settle_host(before, after):
    configure()
    delta = after - before
    if not HOST_BASE <= before <= after <= 500_000_000:
        raise ValueError("Unverified host delta")
    with budget.ledger() as db:
        changed = db.execute(
            "UPDATE charges SET cost=? WHERE stage='internet' AND cost=?",
            (delta, HOST_BOUND),
        )
        if changed.rowcount != 1:
            raise RuntimeError("No active hold")
    usage()
