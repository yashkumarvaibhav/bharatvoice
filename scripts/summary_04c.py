"""Offline statistics from committed SIMULATED observations only."""

import json
from collections import Counter
from pathlib import Path

from scripts.compare_dialogue import read
from scripts.eval_v2.__main__ import rates, table
from scripts.speech_scores import stats

OUT = Path("bench/results-04c")
REPORT = Path("docs/reports/04c-latency-cascade.md")
MARK = "## Measured results"


def load(path):
    return json.loads(path.read_text())


def comparison():
    rows = []
    scripts = []
    for arm in ("rules", "llm", "cascade"):
        path = OUT / arm
        all_rows = []
        for engine in ("reference", "openai", "aws", "local", "all"):
            if engine == "all":
                cases = all_rows
            else:
                cases = read(path / f"{engine}.jsonl")
                all_rows.extend(cases)
            actions = [r for r in cases if r["action"]]
            info = [r for r in cases if r["journey"] == "info"]
            rows.append(
                [
                    arm,
                    engine,
                    *rates(cases, "understood", "accepted", "policy"),
                    *rates(actions, "understood", "accepted"),
                    f"{sum(bool(r['observed']['citations']) for r in info)}/{len(info)}",
                    sum(r["observed"]["kind"] == "verify" for r in info),
                ]
            )
        journeys = read(path / "journeys.jsonl")
        changes = [r for r in journeys if r["id"].startswith("change-")]
        scripts.append(
            [
                arm,
                *rates(journeys, "complete", "outcome"),
                *rates(changes, "complete"),
                sum(r["writes"] for r in changes),
                len(read(path / "timing.jsonl")),
            ]
        )
    return [
        table(
            [
                "Arm",
                "Input",
                "Understood",
                "Accepted",
                "Policy",
                "Action understood",
                "Action accepted",
                "Info cited",
                "Info verify",
            ],
            rows,
        ),
        table(
            [
                "Arm",
                "Complete",
                "Outcome",
                "Change complete",
                "Change writes",
                "Proposal attempts incl. reuse",
            ],
            scripts,
        ),
    ]


def socket_runs():
    return [load(p) for p in sorted(OUT.glob("socket-[0-9]*.json"))]


def timing():
    old = [load(OUT.parent / "results-04b" / f"socket-{i}.json") for i in (1, 2)]
    runs = socket_runs()
    rows = []

    def add(label, data):
        result = stats(data)
        rows.append([label, result["n"], result["p50"], result["p95"]])

    for label, files, key in [("04b", old, "events"), ("04c", runs, "rows")]:
        for metric in ("first_ms", "ack_ms", "signal_ms"):
            values = [x[metric] for f in files for x in f[key] if metric in x]
            if values:
                add(f"{label} {metric}", values)
    add("04b LLM", [x["ms"] for f in old for x in f["llm"]])
    stages = [p for f in runs for p in f["profiles"]]
    for stage, start, end in [
        ("ASR setup or reuse, overlaps speech", "asr_start", "asr_ready"),
        ("Silence to endpoint", "speech_end", "endpoint"),
        ("Endpoint to sent commit", "endpoint", "commit"),
        ("Commit to final", "commit", "final"),
        ("Final to worker", "final", "worker"),
        ("Rules to typed request, fast path", "rules_start", "fast_request"),
        ("LLM wait", "llm_start", "llm_end"),
        ("Control", "control", "decision"),
        ("Decision to template", "decision", "template"),
        ("Final wording", "template", "worded"),
        ("All dialogue and Control", "worker", "view"),
        ("TTS first byte on network", "tts_start", "tts_byte"),
        ("Cache to PCM", "cached", "pcm"),
        ("First PCM to socket send", "pcm", "sent"),
    ]:
        values = [
            round(s[end] - s[start], 2) for s in stages if start in s and end in s
        ]
        if values:
            add(stage, values)
    add(
        "Fake browser scheduling",
        [
            n
            for r in load(Path("docs/reports/04c-barge.json"))
            for n in r["scheduledMs"]
        ],
    )
    return table(["Stage in ms", "N", "p50", "p95"], rows)


def summary():
    parts = [MARK, *comparison(), timing()]
    holdout = read(OUT / "re-used-holdout/reference.jsonl")
    pos = [r for r in holdout if "alternative" not in r["checks"]]
    neg = [r for r in holdout if r not in pos]
    assert (len(pos), len(neg)) == (18, 6)
    parts.append(
        f"Re-used holdout · {rates(pos, 'evidence')[0]} supported with required evidence, {rates(neg, 'evidence')[0]} correct unsupported abstentions and {sum(r['observed']['kind'] == 'verify' for r in holdout)}/24 routed to verification."
    )
    samples = read(OUT / "openai-smoke.jsonl")
    for arm in ("llm", "cascade", "re-used-holdout"):
        samples.extend(read(OUT / arm / "timing.jsonl"))
    samples.extend(read(OUT / "read-timing.jsonl"))
    samples.extend(s for f in socket_runs() for s in f["models"])
    counts = Counter(s["status"] for s in samples if s["status"] != "reuse")
    parts.append(
        "Private OpenAI proposal outcomes across smoke, development, re-used holdout and live, excluding reuse"
    )
    parts.append(table(["Status", "Count"], sorted(counts.items())))
    usage = load(OUT / "usage.json")
    parts.append(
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
                [p, s, n, f"{c / 1e9:.9f}", i or "—", o or "—"]
                for p, s, n, c, i, o in usage
            ],
        )
    )
    for provider in ("openai", "bedrock"):
        total = sum(r[3] for r in usage if r[0] == provider)
        parts.append(f"{provider} total USD {total / 1e9:.9f}")
    return "\n\n".join(parts) + "\n"


if __name__ == "__main__":
    REPORT.write_text(REPORT.read_text().split(MARK)[0].rstrip() + "\n\n" + summary())
