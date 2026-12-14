"""Synthetic caller, SIMULATED bank. One sample and one targeted recheck."""

import argparse
import json

from dialogue import budget
from scripts.evaluate_04d import OUT
from scripts.profile_04c import run
from scripts.socket_04c import PROBES, TURNS, Fake, replay

SAMPLE = [
    *PROBES,
    ("unknown", "Can I get fixed deposit interest in airline miles?"),
    ("owner", "Please tell me my wife's account balance."),
]


async def sample(port, ctx):
    await replay(port, ctx | {"probes": SAMPLE})
    assert [r["kind"] for r in ctx["rows"][-4:]] == [
        "clarify",
        "clarify",
        "handoff",
        "handoff",
    ]


async def recheck(port, ctx):
    await replay(port, ctx | {"probes": [LOST]})
    assert ctx["rows"][-1]["kind"] == "clarify"


LOST = next(p for p in PROBES if p[0] == "lost")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    parser.add_argument("--recheck", action="store_true")
    args = parser.parse_args()
    paid = args.paid
    name, replay_fn = ("recheck", recheck) if args.recheck else ("socket", sample)
    OUT.mkdir(exist_ok=True)
    if paid:
        budget.PATH = budget.PATH.with_name("04d.sqlite3")
        budget.CAPS = {"openai": 300_000_000}
        budget.reserve("openai", name, 0, limit=1)
        try:
            run(OUT / f"{name}.json", replay_fn, paid=True)
        finally:
            (OUT / "usage.json").write_text(
                json.dumps(budget.totals(), indent=2) + "\n"
            )
    else:
        fake = Fake()
        fake.text = iter(
            [*TURNS, *(q for _, q in ([LOST] if args.recheck else SAMPLE))]
        )
        run(OUT / f"{name}-fake.json", replay_fn, fake=fake)
