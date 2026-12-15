"""Optional 07c experiment, never imported by the bank or live call path."""

import argparse
import json
from time import perf_counter

import httpx

from dialogue import budget
from dialogue.answers import approved
from kb.retrieve import body, documents, retrieve, section
from scripts.benchmark.answers import OUT, configure, usage
from scripts.benchmark.multilingual import development_headers
from scripts.benchmark.packing import measure


def experiment():
    import numpy as np

    if not approved():
        raise ValueError("KB digest")
    rows = [p for p, _, _ in documents()[0]]
    model = "text-embedding-3-small"
    with httpx.Client(
        trust_env=False, headers=development_headers(), timeout=45
    ) as client:

        def embed(texts):
            cost = 20 * sum(len(t.encode()) + 4 for t in texts)
            # Leave the full byte-bound reservation in the shared ledger.
            budget.reserve("openai", "embedding", cost)
            r = client.post(
                "https://api.openai.com/v1/embeddings",
                json={"model": model, "dimensions": 512, "input": texts},
            )
            r.raise_for_status()
            data = sorted(r.json()["data"], key=lambda item: item["index"])
            vectors = np.asarray([v["embedding"] for v in data], dtype=np.float32)
            if vectors.shape != (len(texts), 512) or not np.isfinite(vectors).all():
                raise ValueError("Invalid embedding batch")
            return vectors

        corpus = [section(p) + "\n" + body(p) for p in rows]
        matrix = np.vstack(
            [embed(corpus[i : i + 128]) for i in range(0, len(rows), 128)]
        )
        lookup = []

        def fusion(q, limit):
            lexical = retrieve(q, limit=limit)
            start = perf_counter()
            vector = embed([q])[0]
            lookup.append(round(1000 * (perf_counter() - start), 2))
            nearest = [rows[i] for i in np.argsort(-(matrix @ vector))[:limit]]
            scores = {}
            table = {}
            for ranking in (lexical, nearest):
                for rank, p in enumerate(ranking, 1):
                    key = p["id"]
                    scores[key] = scores.get(key, 0) + 1 / (60 + rank)
                    table[key] = p
            return [
                table[k] for k in sorted(scores, key=scores.get, reverse=True)[:limit]
            ]

        return measure(fusion) | {
            "model": model,
            "shape": list(matrix.shape),
            "query_ms": lookup,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true", required=True)
    parser.parse_args()
    configure()
    target = OUT / "fusion.json"
    if target.exists():
        raise SystemExit("Already sampled")
    try:
        target.write_text(json.dumps(experiment(), indent=2) + "\n")
    finally:
        usage()
