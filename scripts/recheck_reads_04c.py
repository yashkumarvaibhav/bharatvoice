"""Re-evaluate only sequences touched by the two new deterministic private reads."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from app.live import spoken_turn
from dialogue import budget
from dialogue.session import explicit_read
from scripts.compare_04c import OUT, Experiment
from scripts.compare_dialogue import read, save
from scripts.eval_v2.data import load
from scripts.eval_v2.replay import database


def recheck(dest, paid=False):
    turns, saved, scripts = load(include_blind=False)
    assert not any(
        explicit_read(spoken_turn(e["text"]))
        for s in scripts
        for e in s["events"]
        if isinstance(e, dict)
    )
    if paid:
        budget.reserve("openai", "read-pass", 0, limit=1)
    c = Experiment(paid)
    if paid:
        c.provider.stage = "read-recheck"
    inventory = []
    with database() as (db, demo):
        for engine, h in {"reference": {}, **saved}.items():
            changed = [
                r
                for r in turns
                if (not h or r["id"] in h)
                and explicit_read(
                    spoken_turn(h[r["id"]]["hypothesis"] if h else r["text"])
                )
            ]
            assert all(
                "sequence" not in r and not r["action"] and r["journey"] == "personal"
                for r in changed
            )
            print(engine, len(changed), flush=True)
            for arm in ("rules", "llm", "cascade"):
                c.arm = arm
                count = len(c.samples)
                rows = c.cases(db, demo, changed, engine, h)
                if arm != "llm":
                    assert len(c.samples) == count
                if not paid:
                    assert all(r["policy"] == ["DENIED_UNVERIFIED"] for r in rows)
                    continue
                new = {r["id"]: r for r in rows}
                path = dest / arm / f"{engine}.jsonl"
                original = read(path)
                for r in original:
                    if r["id"] in new:
                        inventory.append(
                            {"arm": arm, "previous": r, "current": new[r["id"]]}
                        )
                save(path, [new.get(r["id"], r) for r in original])
    save(dest / "read-recheck.jsonl", inventory)
    save(dest / "read-timing.jsonl", c.samples)
    if paid:
        c.provider.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--paid", action="store_true")
    if p.parse_args().paid:
        recheck(OUT, True)
    else:
        with TemporaryDirectory() as path:
            recheck(Path(path))
