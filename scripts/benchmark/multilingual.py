"""Frozen v2 evaluation. No raw transcripts are copied into step evidence."""

import argparse
import hashlib
import os
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from scripts.benchmark import OUT, configure, save, usage
from scripts.compare_04c import Experiment
from scripts.compare_dialogue import read
from scripts.compare_dialogue import save as jsonlines
from scripts.eval_v2.data import load
from scripts.eval_v2.replay import database, journey
from scripts.speech_scores import compare


def development_headers():
    selector = os.getenv("BV_EVAL_KEY", "demo")
    if selector not in ("dev", "demo"):
        raise ValueError("BV_EVAL_KEY must be demo or dev")
    variable = "OPENAI_API_KEY_DEMO" if selector == "demo" else "OPENAI_API_KEY"
    if value := os.getenv(variable, "").strip():
        return {"Authorization": "Bearer " + value}
    filename = "openai-api-key-demo.env" if selector == "demo" else "openai-api-key.env"
    path = Path.home() / ".config/aureka" / filename
    if path.stat().st_mode & 0o077:
        raise PermissionError
    for line in path.read_text().splitlines():
        name, _, value = line.removeprefix("export ").partition("=")
        if name.strip() == variable and value.strip():
            return {"Authorization": "Bearer " + value.strip().strip("\"'")}
    raise ValueError("Missing evaluation credential")


def recognition(turns, saved):
    rows = []
    sources = [Path("bench/unverified.jsonl"), Path("bench/results/rec-openai.jsonl")]
    for kind, refs, hyps in [
        ("Kajal", turns[:184], saved["openai"]),
        ("Rec", read(sources[0]), {h["id"]: h for h in read(sources[1])}),
    ]:
        assert {r["id"] for r in refs} == hyps.keys()
        for r in refs:
            rows.append(
                dict(
                    id=r["id"],
                    language=r["language"],
                    source=kind,
                    **compare(r, hyps[r["id"]]),
                )
            )
    jsonlines(OUT / "edits.jsonl", rows)
    summary = {}
    for kind in ("Kajal", "Rec"):
        for lang in ("en", "hi", "hinglish", "all"):
            group = [
                r
                for r in rows
                if r["source"] == kind and lang in ("all", r["language"])
            ]
            if not group:
                continue
            record = {"n": len(group)}
            for prefix in ("", "roman_"):
                for unit in ("word", "char"):
                    errors, total = (
                        sum(r[prefix + unit + k] for r in group)
                        for k in ("_errors", "s")
                    )
                    record[prefix + unit] = [
                        errors,
                        total,
                        round(100 * errors / total, 2),
                    ]
            summary[kind + "-" + lang] = record
    save(
        "speech.json",
        {
            "bank": "SIMULATED",
            "rec_references": "owner-unverified",
            "inputs": {
                str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources
            },
            "scores": summary,
        },
    )


def scores(rows):
    out = {}
    for lang in ("en", "hi", "hinglish", "all"):
        group = [r["checks"] for r in rows if lang in ("all", r["language"])]
        entities = []
        for c in group:
            keys = c.keys() & {"scope", "operation", "polarity", "target", "retained"}
            if keys or "amount" in c:
                entities.append(
                    all(c[k] for k in keys)
                    and ("amount" not in c or c.get("retained", False))
                )
        out[lang] = {
            "intent": [sum(c["intent"] for c in group), len(group)],
            "entity": [sum(entities), len(entities)],
            "accepted": sum(c["accepted"] for c in group),
        }
    return out


def evaluate(paid=False):
    dest = OUT / ("dev" if paid else "offline")
    turns, saved, scripts = load(include_blind=not paid)
    if not paid:
        recognition(turns, saved)
    dest.mkdir(exist_ok=not paid)
    exp = Experiment(paid)
    exp.arm = "cascade"
    summary = {}
    try:
        with database() as (db, demo):
            traces = [journey(db, demo, r, capture=exp.capture) for r in scripts]
            jsonlines(dest / "journeys.jsonl", traces)
            for engine, h in [("reference", {}), ("openai", saved["openai"])]:
                rows = exp.cases(
                    db, demo, [r for r in turns if r["journey"] != "kb"], engine, h
                )
                jsonlines(dest / (engine + ".jsonl"), rows)
                summary[engine] = scores(rows)
                print(engine, summary[engine], flush=True)
            if not paid:
                probes = [r for r in turns if r["journey"] == "kb"]
                blind = exp.cases(db, demo, probes, "reference", {})
                jsonlines(dest / "reused-kb.jsonl", blind)
                by_id = {r["id"]: r for r in probes}
                for kind in (True, False):
                    checks = [
                        r["checks"]["evidence"]
                        for r in blind
                        if by_id[r["id"]]["supported"] == kind
                    ]
                    summary["supported" if kind else "unsupported"] = [
                        sum(checks),
                        len(checks),
                    ]
    finally:
        if paid:
            exp.provider.close()
            jsonlines(dest / "timing.jsonl", exp.samples)
            summary["statuses"] = dict(Counter(r["status"] for r in exp.samples))
            usage()
        save(dest.name + "/summary.json", summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    if parser.parse_args().paid:
        configure()
        with patch("dialogue.llm.headers", development_headers):
            evaluate(True)
    else:
        evaluate()
