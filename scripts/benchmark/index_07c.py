"""Paid offline build. Reuse the public matrix and private validation vectors."""

import argparse

import httpx
import numpy as np

from dialogue.answers import DIGEST, approved
from kb.hybrid import PATH, build, embed
from scripts.benchmark.fix1 import SCRATCH, cases, configure, usage
from scripts.benchmark.multilingual import development_headers

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", required=True, action="store_true")
    parser.add_argument("--validation", action="store_true")
    args = parser.parse_args()
    configure()
    if not approved():
        raise ValueError("Unapproved corpus")
    try:
        with httpx.Client(headers=development_headers(), trust_env=False) as client:
            if not PATH.exists():
                build(client, DIGEST)
            target = SCRATCH / "validation.npz"
            if args.validation and not target.exists():
                rows = [r for r in cases() if r["route"] != "verify"]
                vectors = embed(client, [r["question"] for r in rows])
                np.savez(
                    target, **{r["id"]: v for r, v in zip(rows, vectors, strict=True)}
                )
    finally:
        usage()
