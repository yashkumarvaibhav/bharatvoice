"""Reconcile the 07c public benchmarks from committed redacted rows, offline."""

import json
from collections import Counter

from scripts.benchmark.answers import OUT
from scripts.benchmark.packing import DEV
from scripts.benchmark.products import read
from scripts.speech_scores import stats


def load(name):
    return json.loads((OUT / f"{name}.json").read_text())


def text_summary():
    dev = load("development")
    gold = {r["id"]: r for r in read(DEV)}
    rows = dev["rows"]
    assert len(gold) == len(rows) == len({r["id"] for r in rows})
    for row in rows:
        assert [p["id"] for p in row["citations"]] == row["passages"]
        assert row["timings_ms"]["worded"] >= 0
        assert row["id"] in gold
    return {
        "routes": dict(Counter(r["route"] for r in rows)),
        "language": dev["by_language"],
        "total": dev["total"],
        "partial_flag": [
            r["id"] for r in rows if any(s.get("partial") for s in r["diagnostics"])
        ],
        "misses": [
            r["id"]
            for r in rows
            if not (r["answered_with_evidence"] or r["correct_abstention"])
        ],
        "writer_ms": stats(
            [s["ms"] for s in dev["requests"] if s["stage"] == "writer"]
        ),
        "manifest_count": len(
            json.loads(DEV.with_name("public-manifest.json").read_text())["facts"]
        ),
    }


def audio_summary():
    data = load("candidate")
    rows = data["rows"]
    assert data["passed"] and len(rows) == len(data["profiles"])
    report = {
        "n": len(rows),
        "writes": data["writes"],
        "warmed": data["warmed"],
        "ack_ms": stats([r.get("ack_ms") for r in rows]),
        "opening_used": sum("opening_used" in p for p in data["profiles"]),
    }
    for cached in (True, False):
        group = [r for r in rows if r["cached"] == cached]
        answers = [r for r in group if r.get("kind") == "answer"]
        good = [r for r in answers if r["exact_evidence"] and r["fact_check"]]
        report["cached" if cached else "uncached"] = {
            "n": len(group),
            "correct": len(good),
            "misses": [[r["language"], r["id"]] for r in group if r not in good],
            "answers_ms": stats([r["first_ms"] for r in answers]),
            "correct_ms": stats([r["first_ms"] for r in good]),
            "all_ms": stats([r.get("first_ms") for r in group]),
        }
    return report


def summary():
    checker = load("checker")
    packing = load("final-packing")
    routing = load("routing")
    ledger = load("usage")
    assert all(item[0] == "openai" for item in ledger)
    return {
        "bank": "SIMULATED",
        "text_candidate": "2b3a7e20b8c222133550d6734b431b9b3b21e7c6",
        "voice_candidate": "9114e59a993e1787ff93d8e22abcf97621f5329c",
        "text": text_summary(),
        "audio": audio_summary(),
        "packing": {k: v for k, v in packing.items() if k != "rows"},
        "routing": {k: v for k, v in routing.items() if k != "rows"},
        "checker": {
            "historical_rejected": checker["historical"]["rejected"],
            "mutations": len(checker["mutations"]),
            "rejected": checker["rejected"],
            "paraphrases": len(checker["paraphrases"]),
            "accepted": checker["accepted"],
        },
        "waiting_median_ms": load("waiting")["median_ms"],
        "reserved_nanodollars": sum(item[3] for item in ledger),
    }


if __name__ == "__main__":
    print(json.dumps(summary(), ensure_ascii=False, indent=2))
