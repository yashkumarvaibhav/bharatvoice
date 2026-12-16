"""Summarize offline SIMULATED gates. Do not publish raw replay or caller data."""

import json
import subprocess
import sys
from pathlib import Path


def summary(directory):
    def read(name):
        return json.loads((directory / name).read_text())

    paired = read("replay")
    fixed = read("fixed")
    binding = read("binding")
    assert not binding["false_rejections"] and not binding["uncorrected"]
    assert binding["wrong"] == 72 and binding["original"] + binding["added"] == 147
    assert fixed["turns"] == fixed["final_correct"] == 78 and not fixed["unnecessary"]
    report = {"bank": "SIMULATED", "inference": False, "binding": binding}
    for gate, n in (("executor", 2379), ("omission", 496), ("boundaries", 6879)):
        report[gate] = read(gate)
        assert report[gate]["total"] == n
    for case, expected in (
        ("probes", "8 of 8 passed"),
        ("reviewer", "0 of 8 cases need review"),
    ):
        assert expected in (directory / case).read_text()
        report[case] = expected
    report["fixed"] = {
        k: fixed[k]
        for k in (
            "cases",
            "turns",
            "final_correct",
            "query_correct",
            "unnecessary",
            "necessary",
            "openings",
        )
    }
    for mode, record in paired["modes"].items():
        totals = record["total"]
        assert (
            totals["r7"] == totals["calls"] == 97
            and totals["turns"] == 308
            and not totals["early_close"]
        )
        report[mode] = totals
    result = subprocess.check_output(
        [sys.executable, "-m", "pytest", "-q", "tests/test_semantic.py"], text=True
    )
    report["counterexamples"] = result.strip().splitlines()[-1].split(" in ")[0]
    if directory.name.startswith("7"):
        for test in ("public_options", "spoken", "semantic_repair", "public_first"):
            module = Path("tests") / f"test_{test}.py"
            if module.exists():
                result = subprocess.check_output(
                    [sys.executable, "-m", "pytest", "-q", str(module)], text=True
                )
                report[test] = result.strip().splitlines()[-1].split(" in ")[0]
    return report


if __name__ == "__main__":
    print(json.dumps(summary(Path(sys.argv[1])), indent=2))
