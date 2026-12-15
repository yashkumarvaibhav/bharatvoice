"""One synthetic live text validation pass, without exposing the private split."""

import argparse
import json
from unittest.mock import patch

from dialogue.llm import Model
from scripts.benchmark.fix1 import SCRATCH, cases, configure, usage
from scripts.benchmark.multilingual import development_headers
from scripts.benchmark.products import evaluate
from scripts.benchmark.validation import grade_route
from scripts.benchmark.visibility import complete


def run():
    target = SCRATCH / "candidate.replay"
    if target.exists():
        raise SystemExit("Already measured")
    model = Model("openai", "live")
    model.stage = "products"
    rows = []
    try:
        for q in cases():
            path = SCRATCH / (q["id"] + ".candidate")
            if not path.exists():
                row = evaluate([q], model)["rows"][0]
                path.write_text(json.dumps(row, ensure_ascii=False))
            row = json.loads(path.read_text())
            samples = row["diagnostics"]
            diag = next((r for r in samples if r.get("stage") == "grounding"), {})
            writer = next((r for r in samples if r.get("stage") == "writer"), {})
            times = row["timings_ms"]
            record = {
                "id": q["id"],
                "category": q["category"],
                "language": row["language"],
                "route": row["route"],
                "dispatch": row["private_route"],
                "kind": row["kind"],
                "reason": row["reason"],
                "queue": row["queue"],
                "text": row["reply"],
                "cited": row["passages"],
                "checker": diag.get("status"),
                "rejections": diag.get("rejections", []),
                "ranked": complete(q, diag.get("ranked", [])),
                "visible": complete(q, diag.get("shown", [])),
                "writer_ms": writer.get("ms"),
                "turn_ms": times["worded"],
                "lookup_ms": times.get("writer_start", 0),
                "local_ms": times["worded"]
                - times.get("writer_start", 0)
                - writer.get("ms", 0),
            }
            record["grade"] = grade_route(q, record)
            rows.append(record)
    finally:
        model.close()
    target.write_text(json.dumps(rows, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", required=True, action="store_true")
    parser.parse_args()
    configure()
    with patch("dialogue.llm.headers", development_headers):
        try:
            run()
        finally:
            usage()
