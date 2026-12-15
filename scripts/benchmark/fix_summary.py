"""D-054 offline aggregates. Reconcile both voice intervals and every text run."""

import json
from collections import Counter

from scripts.benchmark.grounded import OUT
from scripts.speech_scores import stats


def load(name):
    return json.loads((OUT / (name + ".json")).read_text())


def total(rows):
    return sum(row[3] for row in rows)


def aggregate():
    runs = {}
    for name in ("pilot", "guarded", "development-initial", "development"):
        run = load(name)
        requests = run["requests"]
        runs[name] = {
            "by_language": run["by_language"],
            "total": run["total"],
            "decisions": dict(
                Counter(s["status"] for s in requests if s.get("stage") == "grounding")
            ),
            "nanodollars": sum(
                750 * s.get("prompt", 0) + 4500 * s.get("completion", 0)
                for s in requests
            ),
        }
    voice = {}
    for name in ("voice-initial", "voice-vehicle", "product-voice"):
        run = load(name)
        rows = run["rows"]
        voice[name] = {
            "outcomes": dict(Counter(r.get("kind", "failure") for r in rows)),
            "ack_ms": stats([r.get("ack_ms") for r in rows]),
            "all_ms": stats([r.get("first_ms") for r in rows]),
            "answers_ms": stats(
                [r.get("first_ms") for r in rows if r.get("kind") == "answer"]
            ),
            "expected_evidence_ms": stats(
                [r.get("first_ms") for r in rows if r.get("expected_evidence")]
            ),
            "nanodollars": total(run["final_usage"]) - total(run["initial_usage"]),
        }
    return {
        "bank": "SIMULATED",
        "text": runs,
        "voice": voice,
        "nanodollars": total(load("usage")),
    }


if __name__ == "__main__":
    (OUT / "summary.json").write_text(json.dumps(aggregate(), indent=2) + "\n")
