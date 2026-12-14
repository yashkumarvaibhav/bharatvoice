"""Offline recheck of all development inputs affected by explicit scoped corrections."""

from app.live import spoken_turn
from dialogue.session import corrected_ending
from scripts.compare_04c import OUT, Experiment
from scripts.compare_dialogue import read, save
from scripts.eval_v2.data import load
from scripts.eval_v2.replay import database


def main():
    turns, saved, scripts = load(include_blind=False)
    assert not any(
        corrected_ending(spoken_turn(event["text"]))
        for s in scripts
        for event in s["events"]
        if isinstance(event, dict)
    )
    c = Experiment(False)
    c.arm = "cascade"
    dest = OUT / c.arm
    inventory = []
    with database() as (db, demo):
        for engine, h in {"reference": {}, **saved}.items():
            changed = [
                r
                for r in turns
                if (not h or r["id"] in h)
                and corrected_ending(
                    spoken_turn(h[r["id"]]["hypothesis"] if h else r["text"])
                )
            ]
            assert all("sequence" not in r for r in changed)
            if not changed:
                continue
            rows = c.cases(db, demo, changed, engine, h)
            assert not c.promises, "Only deterministic resolutions qualify"
            replacements = {row["id"]: row for row in rows}
            original = read(dest / f"{engine}.jsonl")
            for row in original:
                if row["id"] in replacements:
                    inventory.append(
                        {"previous": row, "current": replacements[row["id"]]}
                    )
            save(
                dest / f"{engine}.jsonl",
                [replacements.get(r["id"], r) for r in original],
            )
    save(dest / "recheck.jsonl", inventory)


if __name__ == "__main__":
    main()
