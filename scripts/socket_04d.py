"""Synthetic caller, SIMULATED bank. One paid run shared by all step checkouts."""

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


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    paid = parser.parse_args().paid
    OUT.mkdir(exist_ok=True)
    if paid:
        budget.PATH = budget.PATH.with_name("04d.sqlite3")
        budget.CAPS = {"openai": 300_000_000}
        budget.reserve("openai", "socket", 0, limit=1)
        try:
            run(OUT / "socket.json", sample, paid=True)
        finally:
            (OUT / "usage.json").write_text(
                json.dumps(budget.totals(), indent=2) + "\n"
            )
    else:
        fake = Fake()
        fake.text = iter([*TURNS, *(q for _, q in SAMPLE)])
        run(OUT / "socket-fake.json", sample, fake=fake)
