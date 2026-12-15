"""Recompute Step 07b metrics from redacted receipts. No providers or DB."""

import json

from scripts.benchmark import OUT as HISTORICAL
from scripts.benchmark.speed import OUT, save
from scripts.speech_scores import stats


def read(name, folder=OUT):
    return json.loads((folder / (name + ".json")).read_text())


def total(rows):
    return sum(r[3] for r in rows)


def latency(rows):
    return {
        "attempts": len(rows),
        "reply_ms": stats([row.get("first_ms") for row in rows]),
        "signal_ms": stats([row.get("signal_ms") for row in rows]),
    }


def aggregate():
    summary = {"bank": "SIMULATED"}
    ledger = read("usage")
    for name in [
        "live-before",
        "live-minimal",
        "live-early",
        "live-adaptive",
        "live-after",
    ]:
        run = read(name)
        profiles = run["profiles"]
        summary[name] = {
            **latency(run["rows"]),
            "speech_to_send_all_generations_ms": stats(
                [round(p["sent"]) for p in profiles]
            ),
            "speech_to_final_ms": stats([round(p["final"]) for p in profiles]),
            "synthesis_ms": stats([round(p["pcm"] - p["tts_start"]) for p in profiles]),
            "asr_streams": sum(r[2] for r in run["final_usage"] if r[1] == "asr")
            - sum(r[2] for r in run["initial_usage"] if r[1] == "asr"),
            "nanodollars": total(run["final_usage"]) - total(run["initial_usage"]),
        }
    for name in ("pauses-before", "pauses-initial", "pauses-early", "pauses"):
        rows = read(name)["rows"]
        summary[name] = {
            "n": len(rows),
            "cuts": sum(r["false_cut"] for r in rows),
            "by_pause_ms": {
                str(p): sum(r["false_cut"] for r in rows if r["pause_ms"] == p)
                for p in sorted({r["pause_ms"] for r in rows})
            },
        }
    hosted = read("internet")
    turns = [t for c in hosted["calls"] for t in c["turns"]]
    previous = [t for c in read("internet", HISTORICAL)["calls"] for t in c["turns"]]
    prompts = {t["prompt"] for t in turns}
    summary["internet_before"] = latency(previous)
    summary["internet_same_prompts_before"] = latency(
        [t for t in previous if t["prompt"] in prompts]
    )
    summary["internet"] = {
        **latency(turns),
        "passed_calls": sum(c["passed"] for c in hosted["calls"]),
        "nanodollars": total(hosted["after"]) - total(hosted["before"]),
    }
    summary["step_nanodollars"] = total(ledger)
    summary["products_nanodollars"] = sum(r[3] for r in ledger if r[1] == "products")
    return summary


if __name__ == "__main__":
    save("summary.json", aggregate())
