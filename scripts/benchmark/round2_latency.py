"""Offline compact product latency. Run with the target checkout on PYTHONPATH."""

import json
import os
import runpy
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

from dialogue import probe, queries
from dialogue.call_state import CallState
from dialogue.generation import Part


def cases():
    tests = runpy.run_path(str(Path(__file__).parents[2] / "tests/test_round2.py"))
    for i, lang in enumerate(tests["LANGS"]):
        for n, prompts in enumerate(tests["FOLLOW"]):
            kid = n < 4
            opening = (
                "AU Kids Savings account"
                if kid
                else "Compare ixigo and Zenith credit cards"
            )
            history = [
                (opening, "OK"),
                ("And eligibility?", "OK"),
                ("Tell me more", "OK"),
            ]
            q = prompts[i]
            proposal = (
                tests["checked"](q, "casa-p439")
                if kid
                else {"type": "personal", "question": q, "intent": "balance"}
            )
            yield history, q, lang, [proposal]
        for n in range(6):
            a, b = tests["OPENINGS"][n % 3], tests["OPENINGS"][(n + 1) % 3]
            owned = tests["PRIVATE"][n // 3]
            texts = [a[i], b[i]]
            texts.insert(n % 3, owned[i])
            q = (", " if n % 2 else (" and ", " और ", " aur ")[i]).join(texts) + "?"
            yield (
                [],
                q,
                lang,
                [
                    {
                        "type": "personal",
                        "question": owned[i],
                        "personal_field": owned[3],
                    },
                    tests["checked"](b[i], b[3]),
                    tests["checked"](a[i], a[3]),
                ],
            )
        for case in tests["OPTIONS"]:
            q = case[i]
            yield [], q, lang, [{"question": q, "type": "public", "status": "clarify"}]


def measure(case):
    history, q, lang, parts = case
    state = CallState(history)
    model = SimpleNamespace(
        samples=[], knowledge_mode="compact", kb_dsn=os.environ["BV_KB_DSN"]
    )

    def writer(*args):
        return {"parts": parts}

    start = perf_counter()
    probe.propose(model, q, lang, state, writer, None, Part)
    elapsed = round(1000 * (perf_counter() - start), 2)
    sample = model.samples[-1]
    assert sample["status"] == "checked"
    return elapsed, sample["evidence_bytes"]


if __name__ == "__main__":
    inputs = list(cases())
    measure(inputs[0])
    times, sizes = zip(*(measure(case) for case in inputs), strict=True)
    print(
        json.dumps(
            {
                "ms": times,
                "p95_ms": sorted(times)[56],
                "max_bytes": max(sizes),
                "hashes": [
                    sha256(x.encode()).hexdigest()
                    for x in [
                        probe.prefix(),
                        probe.COMPACT_SYSTEM,
                        queries.instructions(),
                    ]
                ],
            }
        )
    )
