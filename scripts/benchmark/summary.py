"""Recompute report aggregates from categorical evidence, including failures."""

import json

from scripts.benchmark import OUT, save
from scripts.benchmark.multilingual import scores
from scripts.speech_scores import stats

INR = 92.33  # Federal Reserve H.10, 11 December 2026 observation


def load(name):
    return json.loads((OUT / (name + ".json")).read_text())


def total(usage):
    return sum(r[3] for r in usage)


def timing(calls, rows, charge):
    connected = sum(c.get("connected_ms", 0) for c in calls)
    return {
        "attempted": len(calls),
        "connected_ms": connected,
        "greeting": stats([c.get("greeting_ms") for c in calls]),
        "first": stats([r.get("first_ms") for r in rows]),
        "signal": stats([r.get("signal_ms") for r in rows]),
        "nanodollars": charge,
        "usd_per_attempt": round(charge / 1e9 / len(calls), 6),
        "inr_per_minute": round(charge / 1e9 * INR * 60000 / connected, 3),
    }


def experience(rows):
    completed = [r for r in rows if r["complete"]]
    clarified = [
        r
        for r in rows
        if r.get("clarifications", r.get("replies", []).count("clarify"))
    ]
    return {
        "n": len(rows),
        "completed": len(completed),
        "turns": sum(r["turns"] for r in completed),
        "repeats": sum(r["repeats"] for r in rows),
        "recovered": [sum(r["complete"] for r in clarified), len(clarified)],
    }


def aggregate():
    data = {
        "bank": "SIMULATED",
        "fx_2026_12_11": INR,
        "step_nanodollars": total(load("usage")),
    }
    for name in ("live-before", "live-after"):
        run = load(name)
        item = timing(
            run["calls"],
            run["rows"],
            total(run["final_usage"]) - total(run["initial_usage"]),
        )
        for stage, start, end in [
            ("transcription", "speech_end", "final"),
            ("backend", "final", "view"),
            ("control", "control", "decision"),
            ("synthesis", "tts_start", "pcm"),
        ]:
            item[stage] = stats(
                [
                    round(p[end] - p[start], 2)
                    for p in run["profiles"]
                    if end in p and start in p
                ]
            )
        data[name] = item
    hosted = load("internet")
    data["internet"] = timing(
        hosted["calls"],
        [t for c in hosted["calls"] for t in c["turns"]],
        total(hosted["after"]) - total(hosted["before"]),
    )
    load_rows = load("load")["rows"]
    data["barge"] = stats([r["barge_ms"] for r in load_rows])
    rows = load("outcomes")["rows"]
    paired = [r for r in rows if "menu" in r]
    data["all"] = experience(rows)
    data["paired"] = experience(paired)
    data["menu"] = experience([r["menu"] for r in paired])
    data["offers"] = {k: sum(r[k] for r in rows) for k in ("tp", "fp", "fn")}
    if (OUT / "conditions.json").exists():
        data["conditions"] = {}
        evidence = load("conditions")["rows"]
        for mode in ("clean", "noise", "espeak"):
            group = [r for r in evidence if r["condition"] == mode]
            for lang, checks in scores(group).items():
                selected = [r for r in group if lang in ("all", r["language"])]
                for unit in ("word", "char"):
                    checks[unit] = [
                        sum(r["roman_" + unit + k] for r in selected)
                        for k in ("_errors", "s")
                    ]
                data["conditions"][mode + "-" + lang] = checks
    return data


if __name__ == "__main__":
    save("summary.json", aggregate())
