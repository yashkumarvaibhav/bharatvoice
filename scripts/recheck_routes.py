"""Recheck every sequence touched by the route and ATM recognition changes.

Keep original observations where code paths cannot differ. No label or score
participates in selection. No holdout access.
"""

import argparse
import json
import re

from app.live import spoken_turn
from dialogue.rewrite import clear_route
from scripts.compare_dialogue import (
    OUT,
    Comparison,
    database,
    journey,
    load,
    read,
    save,
)


def affected(text):
    q = spoken_turn(text)
    return bool(clear_route(q) or re.search(r"\ba[ .-]*t[ .-]*m\b|एटीएम|keep|leave", q))


def subset(rows, source):
    def changed(r):
        if source is None:
            return affected(r["text"])
        return r["id"] in source and affected(source[r["id"]]["hypothesis"])

    keys = {r.get("sequence", r["id"]) for r in rows if changed(r)}
    return [r for r in rows if r.get("sequence", r["id"]) in keys]


def run(paid):
    rows, saved, scripts = load(include_blind=False)
    groups = {
        engine: subset(rows, h) for engine, h in {"reference": None, **saved}.items()
    }
    journeys = [
        s
        for s in scripts
        if any(affected(e["text"]) for e in s["events"] if isinstance(e, dict))
    ]
    print("Recheck", len(journeys), {k: len(v) for k, v in groups.items()}, flush=True)
    c = Comparison("openai" if paid else "fake")
    if paid:
        c.provider.stage = "recheck"
    dest = OUT / ("openai" if paid else "fake")
    dest.mkdir(exist_ok=True)
    old = OUT / ("first-openai" if paid else "rules")
    selected = {}

    def merge(engine, new):
        prior = read(old / f"{engine}.jsonl")
        updated = {r["id"]: r for r in new}
        selected[engine] = list(updated)
        result = [updated.get(row["id"], row) for row in prior]
        assert set(updated) <= {r["id"] for r in prior}
        if not paid:
            assert json.loads(json.dumps(result)) == prior
        save(dest / f"{engine}.jsonl", result)
        print(
            engine,
            len(new),
            sum(
                x["checks"].get("complete", x["checks"].get("understood", False))
                for x in result
            ),
            flush=True,
        )

    with database() as (db, demo):
        merge("journeys", [journey(db, demo, s, capture=c.capture) for s in journeys])
        for e, group in groups.items():
            merge(e, c.cases(db, demo, group, e, saved.get(e, {})))
    save(dest / "time.jsonl", c.samples)
    (dest / "rechecked.json").write_text(json.dumps(selected, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    run(parser.parse_args().paid)
