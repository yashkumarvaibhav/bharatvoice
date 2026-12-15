"""07b matched loopback replay. Use one step ledger across speech and text."""

import argparse
import json
from pathlib import Path

from dialogue import budget
from scripts.benchmark.socket import Fake, replay
from scripts.profile_04c import run

OUT = Path("bench/results-07b")


def save(name, data):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def configure():
    budget.configure_demo(budget.PATH.with_name("07b.sqlite3"), 100, 100)


def usage():
    save("usage.json", budget.totals())


class FastFake(Fake):
    def for_call(self):
        recogniser = super().for_call()
        recogniser.early_commit = True
        return recogniser


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["before", "after"])
    parser.add_argument("--paid", action="store_true")
    args = parser.parse_args()
    target = OUT / (("live-" if args.paid else "fake-") + args.phase + ".json")
    OUT.mkdir(exist_ok=True)
    if args.paid:
        configure()
        if target.exists():
            raise SystemExit("Already sampled")
        try:
            run(target, replay, paid=True)
        finally:
            usage()
    else:
        run(target, replay, fake=FastFake())
