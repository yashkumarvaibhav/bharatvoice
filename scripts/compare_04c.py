"""SIMULATED v2, development only by default. Share identical redacted inputs."""

import argparse
import json
from concurrent.futures import Future
from pathlib import Path
from tempfile import TemporaryDirectory

from dialogue import budget
from dialogue.llm import LIVE_SECONDS, Deadline
from scripts.compare_dialogue import Comparison, Instrumented, save
from scripts.eval_v2.data import load
from scripts.eval_v2.replay import database, journey
from scripts.profile_04c import OUT


class Experiment(Comparison):
    def __init__(self, paid):
        super().__init__("openai" if paid else "fake")
        self.promises = {}
        self.arm = "rules"

    def propose(self, turn, state):
        key = (turn, json.dumps(state, sort_keys=True))
        with self.lock:
            first = key not in self.promises
            result = self.promises.setdefault(key, Future())
        if first:
            try:
                output = super().propose(turn, state)
                if self.local.model.samples[-1]["ms"] > LIVE_SECONDS * 1000:
                    raise Deadline
            except Exception as exc:  # noqa: BLE001 - share failure without payload
                result.set_exception(
                    type(exc)() if isinstance(exc, TimeoutError) else ConnectionError()
                )
            else:
                result.set_result(output)
        else:
            self.samples.append({"status": "reuse"})
        return result.result()

    def capture(self, submit, language):
        session = Instrumented(submit, language)
        if self.arm != "rules":
            session.provider = self
            session.cascade = self.arm == "cascade"
        return session


def experiment(out, paid=False, holdout=False):
    turns, saved, scripts = load(include_blind=holdout)
    if holdout:
        if not paid:
            raise ValueError("Separate final pass only")
        budget.reserve("openai", "holdout", 0, limit=1)
        turns = [r for r in turns if r["journey"] == "kb"]
        saved = {}
        scripts = []
    c = Experiment(paid)
    if holdout:
        c.provider.stage = "re-used holdout"
    with database() as (db, demo):
        for arm in ["cascade"] if holdout else ["rules", "llm", "cascade"]:
            c.arm = arm
            dest = out / ("re-used-holdout" if holdout else arm)
            dest.mkdir(parents=True, exist_ok=True)
            start = len(c.samples)
            if scripts:
                traces = [journey(db, demo, r, capture=c.capture) for r in scripts]
                save(dest / "journeys.jsonl", traces)
                print(
                    arm,
                    "journeys",
                    sum(r["checks"]["complete"] for r in traces),
                    flush=True,
                )
            for engine, h in {"reference": {}, **saved}.items():
                rows = c.cases(db, demo, turns, engine, h)
                save(dest / f"{engine}.jsonl", rows)
                save(dest / "timing.jsonl", c.samples[start:])
                print(
                    arm,
                    engine,
                    len(rows),
                    sum(r["checks"]["accepted"] for r in rows),
                    len(c.promises),
                    flush=True,
                )
                if not paid:
                    assert (dest / f"{engine}.jsonl").read_bytes() == (
                        out / "rules" / f"{engine}.jsonl"
                    ).read_bytes()
                else:
                    print(budget.totals(), flush=True)
            if not paid:
                assert (dest / "journeys.jsonl").read_bytes() == (
                    out / "rules" / "journeys.jsonl"
                ).read_bytes()
    if paid:
        c.provider.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--paid", action="store_true")
    p.add_argument("--reused-holdout", action="store_true")
    args = p.parse_args()
    if args.paid:
        experiment(OUT, True, args.reused_holdout)
    else:
        with TemporaryDirectory() as tmp:
            experiment(Path(tmp))
