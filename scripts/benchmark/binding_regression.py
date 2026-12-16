"""Offline SIMULATED regression against the saved validation calls and 07g replay."""

import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from dialogue.llm import Model
from scripts.benchmark import probe_validation as validation
from scripts.benchmark import rubrics
from scripts.benchmark.proposals import Tape, as_calls


def bound_ids(t):
    return {b["row"] for d in t["diagnostics"] for b in d.get("bindings", [])}


def compare(old, new):
    counts = Counter()
    for a, b in zip(old["turns"], new["turns"], strict=True):
        counts["turns"] += 1
        counts["unchanged_flow"] += all(
            a[k] == b[k]
            for k in (
                "kind",
                "team",
                "outcomes",
                "before_verification",
                "verified",
                "accepted",
            )
        )
        counts["sources_retained"] += set(a["sources"]) <= set(b["sources"])
        counts["previous_rows"] += len(bound_ids(a))
        counts["retained_rows"] += len(bound_ids(a) & bound_ids(b))
        counts["added_rows"] += len(bound_ids(b) - bound_ids(a))
        for d in b["diagnostics"]:
            for conflict in d.get("conflicts", []):
                counts[conflict["reason"]] += 1
            for binding in d.get("bindings", []):
                if binding["requested"] and binding["requested"] != binding["row"]:
                    assert any(
                        e["reason"] == "current_constraint"
                        and e["decision"] == "corrected"
                        and e["fields"]
                        and e["rows"] == [binding["requested"], binding["row"]]
                        for e in d["conflicts"]
                    )
    return counts


def main():
    target = validation.OUTPUT.with_name("fix2.json")
    baseline = json.loads(target.with_name("replay.json").read_text())
    report = {
        "bank": "SIMULATED",
        "scope": "offline only, original tapes versus 07g final replay, excluding suppressed calls",
    }
    total = Counter()
    scored = []
    with (
        TemporaryDirectory(dir=validation.PRIVATE) as work,
        patch("dialogue.cache_writer.receive", side_effect=AssertionError("offline")),
        patch("dialogue.llm.Model.connect", side_effect=AssertionError("offline")),
    ):
        for name, filename in validation.FILES.items():
            cases = rubrics.read(Path("../logs") / filename)
            recordings = rubrics.read(validation.PRIVATE / (name + ".jsonl"))
            original = rubrics.read(validation.PRIVATE / (name + "-final.jsonl"))
            model = Model("openai")
            model.tape = Tape.load(recordings)
            path = Path(work) / (name + ".jsonl")
            with patch("dialogue.generation.completion", model.tape.completion):
                rubrics.record(path, as_calls(cases), model, True)
            counts = Counter()
            rows = []
            for case, tape, old, new in zip(
                cases, recordings, original, rubrics.read(path), strict=True
            ):
                assert case["id"] == old["id"] == new["id"] == tape["id"]
                if any(None in t["proposals"] for t in tape["turns"]):
                    counts["excluded"] += 1
                    continue
                counts["calls"] += 1
                counts.update(compare(old, new))
                new["tests"] = rubrics.assertions(case, new, {})
                rows.append(new)
            total.update(counts)
            scored.extend(rows)
            report[name] = {"checks": counts, "scores": rubrics.aggregate(rows)}
    report["total"] = {"checks": total, "scores": rubrics.aggregate(scored)}
    for name in [*validation.FILES, "total"]:
        group = report[name]
        c = group["checks"]
        assert c["turns"] == c["unchanged_flow"] == c["sources_retained"], c
        assert c["previous_rows"] == c["retained_rows"], c
        for metric, old in baseline[name]["after"].items():
            new = group["scores"][metric]
            assert (
                new["n"] >= old["n"]
                and new["n"] - new["pass"] <= old["n"] - old["pass"]
            ), (name, metric, old, new)
    target.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["total"]))


if __name__ == "__main__":
    main()
