"""Rebuild comparison tables from committed outcomes. No requests or holdout questions."""

import json
from collections import Counter
from pathlib import Path

from scripts.compare_dialogue import OUT, read
from scripts.eval_v2.__main__ import fraction, rates, table
from scripts.speech_scores import stats

REPORT = Path("docs/reports/04b-dialogue-llm.md")
BASE = Path("bench/results-v2")
MARK = "## Measured comparison"


def summary():
    cases = []
    journeys = []
    blind = []
    for title, path in [
        ("04a", BASE),
        ("Rules", OUT / "rules"),
        ("OpenAI", OUT / "openai"),
    ]:
        for engine in ("reference", "openai", "aws", "local"):
            rows = read(path / f"{engine}.jsonl")
            if engine == "reference":
                if path != BASE:
                    rows += read(path / "blind.jsonl")
                assert len(rows) == len({r["id"] for r in rows}) == 255
                probes = [r for r in rows if r["journey"] == "kb"]
                covered = [r for r in probes if "alternative" not in r["checks"]]
                assert len(covered) == 18
                blind.append(
                    [
                        title,
                        fraction(covered, "evidence"),
                        fraction([r for r in probes if r not in covered], "evidence"),
                    ]
                )
            actions = [x for x in rows if x["action"]]
            cases.append(
                [
                    title,
                    engine,
                    len(rows),
                    *rates(rows, "heard", "intent", "understood", "accepted", "policy"),
                    *rates(actions, "understood", "accepted"),
                ]
            )
        traces = read(path / "journeys.jsonl")
        changes = [x for x in traces if x["id"].startswith("change-")]
        journeys.append(
            [
                title,
                *rates(traces, "policy", "replies", "outcome", "complete"),
                *rates(changes, "complete"),
                sum(x["writes"] for x in changes),
            ]
        )
    parts = [
        MARK,
        "All banking is SIMULATED. Each cell counts successes over applicable observations. Input names refer to the source of the text. The AWS column in the detailed speech tables uses saved transcription, with no fresh speech recognition.",
        table(
            [
                "Dialogue",
                "Input",
                "N",
                "Heard",
                "Intent",
                "Understood",
                "Accepted",
                "Policy",
                "Action understood",
                "Action accepted",
            ],
            cases,
        ),
        table(
            [
                "Dialogue",
                "Policy",
                "Replies",
                "Outcome",
                "Complete",
                "Change complete",
                "Change writes",
            ],
            journeys,
        ),
        table(["Dialogue", "Supported citations", "Unsupported abstentions"], blind),
    ]
    usage = json.loads((OUT / "usage.json").read_text())
    latency = []
    for label, source in [
        ("First pass", "first-openai/time"),
        ("Recheck", "openai/time"),
        ("Blind", "openai/blind-time"),
    ]:
        attempts = read(OUT / f"{source}.jsonl")
        measure = stats([x.get("ms") for x in attempts])
        counts = Counter(x["status"] for x in attempts)
        latency.append(
            [
                label,
                measure["n"],
                counts["ok"],
                counts["reuse"],
                measure["p50"],
                measure["p95"],
                sum(x.get("prompt", 0) for x in attempts),
                sum(x.get("completion", 0) for x in attempts),
            ]
        )
    parts.extend(
        [
            "### Model time and cost",
            table(
                [
                    "Phase",
                    "Requests",
                    "Valid",
                    "Reused",
                    "p50 ms",
                    "p95 ms",
                    "Input tokens",
                    "Output tokens",
                ],
                latency,
            ),
            table(
                [
                    "Provider",
                    "Stage",
                    "Count",
                    "USD reserved",
                    "Input tokens",
                    "Output tokens",
                ],
                [
                    [provider, stage, n, f"{cost / 1e9:.8f}", i or "—", o or "—"]
                    for provider, stage, n, cost, i, o in usage
                ],
            ),
        ]
    )
    for provider in ("openai", "bedrock"):
        total = sum(row[3] for row in usage if row[0] == provider)
        assert total <= 10**9
        parts.append(f"**{provider} total USD {total / 1e9:.8f}**")
    return "\n\n".join(parts) + "\n"


if __name__ == "__main__":
    text = REPORT.read_text().split(MARK)[0].rstrip()
    REPORT.write_text(text + "\n\n" + summary())
