"""Fail closed on corpus, oracle or saved hypothesis drift."""

import hashlib
import json
from pathlib import Path

ROOT = Path("bench/eval-v2")
PIN = "8017b23647341ba6864f20369cbf2bb120af94cba4c72904ccca6c93d9831f15"


def verify(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Changed input {path}")


def load(*, include_blind=True):
    manifest = ROOT / "manifest.json"
    verify(manifest, PIN)
    spec = json.loads(manifest.read_text())
    if {f.name for f in ROOT.iterdir()} != set(spec["sha256"]) | {manifest.name}:
        raise ValueError("Unexpected corpus inventory")
    for name, digest in spec["sha256"].items():
        if name != "blind.jsonl" or include_blind:
            verify(ROOT / name, digest)
    for name, digest in spec["inputs"].items():
        verify(Path(name), digest)
    verify(Path(spec["original"]), spec["sha256"]["original.jsonl"])

    def read(name):
        return list(
            map(json.loads, (ROOT / (name + ".jsonl")).read_text().splitlines())
        )

    turns = []
    for row, label in zip(read("original"), read("labels"), strict=True):
        if row["id"] != label["id"]:
            raise ValueError("Label alignment")
        turns.append(row | label)
    saved = {}
    for engine in ("openai", "aws", "local"):
        lines = Path(f"bench/results/{engine}.jsonl").read_text().splitlines()
        saved[engine] = {h["id"]: h for h in map(json.loads, lines)}
        if len(lines) != len(saved[engine]) or not saved[engine].keys() <= {
            r["id"] for r in turns
        }:
            raise ValueError("Hypothesis alignment")
    return (
        turns + read("new") + (read("blind") if include_blind else []),
        saved,
        read("journeys"),
    )
