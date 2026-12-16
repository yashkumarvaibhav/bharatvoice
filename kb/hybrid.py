"""Local semantic index. Only the redacted public query needs a remote embedding."""

from functools import cache
from pathlib import Path

import numpy as np

from dialogue import budget
from kb.retrieve import UNSAFE, body, section
from kb.search import index

MODEL = "text-embedding-3-small"
PATH = Path(__file__).resolve().parents[1] / "data/kb/vectors.npz"


@cache
def corpus():
    return [
        p
        for p, _, _ in index()
        if p["text"] and not UNSAFE.search(p["text"] + " " + section(p))
    ]


def embed(client, texts, *, sample=None):
    if any(UNSAFE.search(text) for text in texts):
        raise ValueError("Unsafe embedding input")
    bound = 20 * sum(len(t.encode()) + 8 for t in texts)
    ticket = budget.reserve("openai", "embedding", bound)
    if sample is not None:
        sample.update(unreceipted_bound=bound)
    response = client.post(
        "https://api.openai.com/v1/embeddings",
        json={"model": MODEL, "dimensions": 512, "input": texts},
        timeout=45 if len(texts) > 1 else 2,
    )
    response.raise_for_status()
    body_json = response.json()
    prompt = body_json["usage"]["prompt_tokens"]
    cost = budget.settle(ticket, prompt, 0, rates=(20, 0))
    if sample is not None:
        sample.pop("unreceipted_bound", None)
        sample.update(prompt=prompt, nanodollars=cost, written=0)
    data = sorted(body_json["data"], key=lambda item: item["index"])
    matrix = np.asarray([item["embedding"] for item in data], dtype=np.float32)
    if matrix.shape != (len(texts), 512) or not np.isfinite(matrix).all():
        raise ValueError("Invalid embedding response")
    return matrix


def build(client, digest):
    rows = corpus()
    lines = [section(p) + "\n" + body(p) for p in rows]
    matrix = np.vstack(
        [embed(client, lines[i : i + 96]) for i in range(0, len(lines), 96)]
    )
    np.savez_compressed(
        PATH, model=MODEL, digest=digest, ids=[p["id"] for p in rows], matrix=matrix
    )


@cache
def matrix():
    from dialogue.answers import DIGEST

    with np.load(PATH, allow_pickle=False) as z:
        if (
            str(z["model"]) != MODEL
            or str(z["digest"]) != DIGEST
            or z["ids"].tolist() != [p["id"] for p in corpus()]
        ):
            raise ValueError("Stale index")
        return z["matrix"]


def nearest(vector, n=60):
    scores = np.einsum("ij,j->i", matrix(), vector)
    return [corpus()[i] for i in np.argsort(-scores)[:n]]
