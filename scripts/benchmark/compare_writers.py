"""Checkpoint validation-only writer samples privately. Never put raw drafts in git."""

import argparse
import json
import random
from concurrent.futures import ThreadPoolExecutor
from threading import local
from time import perf_counter
from unittest.mock import patch

from dialogue import budget
from dialogue.llm import Model
from dialogue.writer import ANSWER, PRICES, WRITE, completion
from kb.hybrid import embed
from kb.pack import evidence, pack
from kb.retrieve import retrieve
from scripts.benchmark.fix1 import SCRATCH, cases, configure, usage
from scripts.benchmark.multilingual import development_headers

worker = local()


def client():
    if not hasattr(worker, "model"):
        worker.model = Model("openai")
        worker.model.connect()
    return worker.model


def prepare(row):
    path = SCRATCH / (row["id"] + ".query")
    if path.exists():
        return
    q = row["question"]
    model = client()
    t = perf_counter()
    vector = embed(model.client, [q])[0]
    elapsed = round((perf_counter() - t) * 1000)
    ranked = retrieve(q, limit=35, vector=vector)
    rows = pack(q, ranked)
    path.write_text(
        json.dumps(
            {
                "ranked": [r["id"] for r in ranked],
                "packed": [r["id"] for r in rows],
                "embedding_ms": elapsed,
                "lookup_ms": round((perf_counter() - t) * 1000),
            }
        )
    )


def run(pair):
    name, row = pair
    path = SCRATCH / (name + "-" + row["id"] + ".draft")
    if path.exists():
        return
    from dialogue.answers import approved_passages

    model = client()
    model.writer_model = name
    search = json.loads((SCRATCH / (row["id"] + ".query")).read_text())
    data = {
        "question": row["question"],
        "language": row["language"],
        "rows": [evidence(approved_passages()[k]) for k in search["packed"]],
    }
    try:
        result = completion(model, "writer", WRITE, data, ANSWER, 850)
    except budget.Limit:
        raise
    except Exception as e:  # noqa: BLE001 - categorical diagnostics only
        result = {"error": type(e).__name__}
    path.write_text(
        json.dumps({"output": result, "sample": model.samples[-1]}, ensure_ascii=False)
    )
    print(name, row["id"], model.samples[-1], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", required=True, action="store_true")
    parser.add_argument(
        "--models", nargs="+", choices=list(PRICES), default=list(PRICES)
    )
    parser.add_argument("--limit", type=int, default=90)
    args = parser.parse_args()
    configure()
    questions = [q for q in cases() if q["route"] != "verify"]
    random.Random(58).shuffle(questions)
    questions = questions[: args.limit]
    try:
        with (
            patch("dialogue.llm.headers", development_headers),
            ThreadPoolExecutor(4) as pool,
        ):
            list(pool.map(prepare, questions))
            list(pool.map(run, [(m, q) for q in questions for m in args.models]))
    finally:
        usage()
