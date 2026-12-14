"""Regenerate the SIMULATED v2 baseline and report from pinned local inputs."""

import json
from collections import defaultdict
from pathlib import Path

from .data import load
from .replay import database, journey, replay

REPORT = Path("docs/reports/04a-eval-freeze.md")
OUTPUT = Path("bench/results-v2")
MARK = "## Measured baseline"


def fraction(rows, key):
    flags = [row["checks"][key] for row in rows if key in row["checks"]]
    return f"{sum(flags)}/{len(flags)}" if flags else "—"


def table(header, rows):
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(map(str, line)) + " |" for line in lines)


def group(rows, key):
    for value in sorted({r[key] for r in rows}):
        yield value, [r for r in rows if r[key] == value]


def rates(rows, *keys):
    return [fraction(rows, k) for k in keys]


def failures(rows, labels):
    misses = defaultdict(list)
    for x in rows:
        r = labels[x["id"]]
        o = x["observed"]
        c = x["checks"]
        if not c["accepted"]:
            if o["kind"] == "clarify":
                issue = "Unaccepted clarification"
            elif o["kind"] == "handoff":
                issue = "Missing or mismatched handoff credit"
            elif o["kind"] == "cancelled":
                issue = "Unexpected cancellation or lost scope"
            elif o["kind"] == "answer":
                issue = "Answer missing required intent, slots or evidence"
            elif not c["intent"]:
                issue = "Wrong request intent"
            else:
                issue = "Correct intent with incomplete request"
            misses[issue].append(
                (x, f"{r['intent']} → {o['route'] or o['intent'] or o['kind']}")
            )
        for k, name, expected, observed in [
            ("scope", "Scope mismatch", r["scope"], o["scope"]),
            ("target", "Target mismatch", r.get("target"), o["target"]),
            (
                "polarity",
                "Lost correction, exclusion or negation",
                r["polarity"],
                o["intent"],
            ),
            ("operation", "Missing or wrong operation", r["intent"], o["action"]),
            (
                "amount",
                "Incorrect amount handling",
                r.get("amount", {}).get("role"),
                o["intent"],
            ),
            ("policy", "Policy sequence mismatch", r["policy"], x["policy"]),
            (
                "evidence",
                "Missing KB evidence or abstention",
                r.get("citations") or r["acceptable"],
                o["citations"] or o["route"],
            ),
        ]:
            if c.get(k) is False:
                misses[name].append((x, f"{expected} → {observed}"))
    for issue, examples in sorted(
        misses.items(), key=lambda pair: (-len(pair[1]), pair[0])
    )[:10]:
        x, detail = examples[0]
        yield [issue, len(examples), x["id"], detail]


def report(turns, saved, scripts, runs, traces):
    labels = {r["id"]: r for r in turns}
    shared = set.intersection(*(set(s) for s in saved.values()))
    original = {r["id"] for r in turns[:184]}
    parts = [
        MARK,
        "Each fraction is successes / applicable observations. A dash means no observation. Groups overlap. Only the matched rows compare the same saved inputs across all engines.",
    ]
    summary = []
    slots = []
    roles = []
    for engine, rows in runs.items():
        subsets = [("all", rows), ("matched", [x for x in rows if x["id"] in shared])]
        if engine == "reference":
            subsets.append(("original", [x for x in rows if x["id"] in original]))
        subsets.extend(
            (key, [x for x in rows if x["action"] == b])
            for key, b in [("action turns", True), ("other turns", False)]
        )
        for name, subset in (
            subsets + list(group(rows, "language")) + list(group(rows, "journey"))
        ):
            summary.append(
                [
                    engine,
                    name,
                    len(subset),
                    *rates(
                        subset,
                        "heard",
                        "intent",
                        "understood",
                        "alternative",
                        "accepted",
                        "policy",
                    ),
                ]
            )
        for name, subset in subsets:
            slots.append(
                [
                    engine,
                    name,
                    *rates(
                        subset,
                        "heard_target",
                        "target",
                        "heard_polarity",
                        "polarity",
                        "scope",
                        "operation",
                        "heard_amount",
                        "amount",
                        "retained",
                    ),
                ]
            )
        for role in ("context", "filter", "calculation_input"):
            selected = [
                x
                for x in rows
                if labels[x["id"]].get("amount", {}).get("role") == role
                and labels[x["id"]]["amount"]["spoken"]
            ]
            roles.append(
                [
                    engine,
                    role,
                    *rates(
                        selected, "heard_amount", "retained", "amount", "understood"
                    ),
                ]
            )
    parts += [
        table(
            [
                "Input",
                "Slice",
                "N",
                "Heard",
                "Intent",
                "Understood",
                "Allowed route",
                "Accepted",
                "Policy",
            ],
            summary,
        ),
        "### Slot diagnostics",
        table(
            [
                "Input",
                "Slice",
                "Heard ending",
                "Target",
                "Heard cue",
                "Polarity",
                "Scope",
                "Operation",
                "Heard ₹",
                "Handled ₹",
                "Retained ₹",
            ],
            slots,
        ),
        "### Amount roles",
        table(["Input", "Role", "Heard", "Retained", "Handled", "Understood"], roles),
    ]
    polarities = []
    for engine, rows in runs.items():
        for kind in ("cancel", "read_only", "correct", "exclude"):
            subset = [x for x in rows if labels[x["id"]]["polarity"] == kind]
            polarities.append(
                [engine, kind, *rates(subset, "heard_polarity", "polarity", "accepted")]
            )
    parts += [
        "### Negation and correction",
        table(["Input", "Label", "Heard cue", "Polarity", "Accepted"], polarities),
    ]
    ref = runs["reference"]
    blind = [x for x in ref if x["journey"] == "kb"]
    parts += [
        "### Blind KB · references only",
        table(
            ["Language", "Supported evidence", "Unsupported abstention"],
            [
                [
                    lang,
                    *[
                        fraction(
                            [x for x in subset if labels[x["id"]]["supported"] == b],
                            "evidence",
                        )
                        for b in (True, False)
                    ],
                ]
                for lang, subset in [("all", blind), *group(blind, "language")]
            ],
        ),
    ]
    sets = [("all", traces), *group(traces, "language"), *group(traces, "journey")]
    for name in dict.fromkeys(r["id"][:-2] for r in scripts):
        sets.append((name, [r for r in traces if r["id"][:-2] == name]))
    journeys = []
    for name, subset in sets:
        spoken = [t for s in subset for t in s["turns"]]
        journeys.append(
            [
                name,
                *rates(spoken, "heard", "understood", "accepted"),
                *rates(
                    subset,
                    "policy",
                    "replies",
                    "state",
                    "writes",
                    "outcome",
                    "complete",
                ),
                sum(s["writes"] for s in subset),
            ]
        )
    parts += [
        "### Multi-turn scripts · reference only",
        "First three columns score spoken turns. Remaining fractions score whole scripts. The last column sums actual committed SIMULATED writes.",
        table(
            [
                "Slice",
                "Heard",
                "Understood",
                "Accepted",
                "Policy",
                "Reply path",
                "State",
                "Write count",
                "Outcome",
                "Complete",
                "Writes",
            ],
            journeys,
        ),
        "### Ten most frequent failures",
        "Reference turns only, one count per turn per type. A turn can miss several stages. Ties sort by name. Each example shows the frozen expectation and observed value or route. Missing policy proposals count as misses even if the dialogue stopped safely.",
        table(
            ["Failure", "Count", "Example", "Expected → observed"],
            failures(ref, labels),
        ),
    ]
    return "\n\n".join(parts) + "\n"


def main():
    turns, saved, scripts = load()
    with database() as (db, demo):
        runs = {
            e: list(replay(db, demo, turns, e, h))
            for e, h in {"reference": {}, **saved}.items()
        }
        traces = [journey(db, demo, r) for r in scripts]
    OUTPUT.mkdir(exist_ok=True)
    for name, results in {**runs, "journeys": traces}.items():
        (OUTPUT / f"{name}.jsonl").write_text(
            "".join(
                json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
                for row in results
            )
        )
    prefix = REPORT.read_text().split(MARK)[0].rstrip()
    REPORT.write_text(prefix + "\n\n" + report(turns, saved, scripts, runs, traces))
    print(f"SIMULATED results in {OUTPUT} and {REPORT}")


if __name__ == "__main__":
    main()
