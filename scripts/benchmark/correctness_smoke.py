"""SIMULATED 07j text pilot. Offline by default. No speech or grading."""

import argparse
import json
import os
from contextlib import ExitStack
from pathlib import Path
from secrets import token_bytes
from time import monotonic
from unittest.mock import patch

from app.live import open_call
from dialogue import budget, cache_writer
from scripts.benchmark.compare_writers import measurements, projection
from scripts.benchmark.transfer_replay import ROOT, database, rubrics
from scripts.speech_scores import stats
from voice.early import current_claim

CAP = 100_000_000


def smoke(paid):
    cases = rubrics.read(ROOT / "pilot-d0b0b66" / "luna-low-compact.jsonl")
    assert len(cases) == 1 and len(cases[0]["turns"]) == 4
    assert all(t["keypad"] is None and t["kind"] == "answer" for t in cases[0]["turns"])
    turns = cases[0]["turns"]
    if paid and (os.getenv("CI") or os.getenv("GITHUB_ACTIONS")):
        raise RuntimeError("Offline only in CI")
    if not os.getenv("BV_KB_DSN"):
        raise ValueError("Missing approved local KB connection")
    log = []
    with ExitStack() as stack:
        db, _ = stack.enter_context(database())
        stack.enter_context(
            patch.dict(os.environ, {"DATABASE_URL": db.info.dsn, "DIALOGUE": "cascade"})
        )
        for name in ("META_MODEL_API_KEY", "OPENAI_API_KEY", "BV_HOSTED"):
            os.environ.pop(name, None)
        # This validation pilot permits only the compact Luna endpoint.
        stack.enter_context(
            patch(
                "kb.hybrid.embed", side_effect=RuntimeError("smoke excludes embeddings")
            )
        )
        if paid:
            folder = Path.home() / ".local/state/bharatvoice/07j-validation"
            folder.mkdir(parents=True, mode=0o700, exist_ok=False)
            budget.configure_demo(folder / "ledger.sqlite3", 10, 10)
        else:
            stack.enter_context(patch.object(budget, "reserve", return_value=1))
            stack.enter_context(patch.object(budget, "settle", return_value=0))
            stack.enter_context(
                patch.object(
                    cache_writer,
                    "receive",
                    side_effect=[
                        (
                            t["proposals"][0],
                            {
                                "prompt_tokens": 1,
                                "completion_tokens": 1,
                                "prompt_tokens_details": {"cache_write_tokens": 0},
                            },
                        )
                        for t in turns
                    ],
                )
            )
        call = open_call(token_bytes(32))
        model = call.session.provider
        stack.callback(call.control.conn.close)
        stack.callback(call.close)
        stack.callback(model.close)
        assert model.knowledge_mode == "compact"
        for i, t in enumerate(turns):
            started = monotonic()
            heard = []
            marker = current_claim.set(lambda line, *_, heard=heard: heard.append(line))
            start = len(model.samples)
            try:
                view = call.step(call.cursor, "turn", t["question"])
            finally:
                current_claim.reset(marker)
            samples = model.samples[start:]
            writers = [s for s in samples if s["stage"] == "writer"]
            diag = samples[-1]
            assert all(
                s["model"] == "gpt-6-luna" and s["provider"] == "openai"
                for s in writers
            )
            log.append(
                {
                    "turn": i + 1,
                    "kind": view["kind"],
                    "ms": round((monotonic() - started) * 1000),
                    "retrieval_ms": diag.get("retrieval_ms"),
                    "evidence_count": len(diag.get("evidence_ids", [])),
                    "matching_validation_sources": set(t["sources"])
                    == {p["id"] for p in view["sources"]},
                    "opening_equals_reply": heard == [view["text"]],
                    "rows": [b["row"] for b in diag["bindings"]],
                    "answered_by": diag.get("answered_by"),
                    "fallback": diag.get("fallback_reason"),
                    "status": [s["status"] for s in writers],
                    "usage": measurements(writers),
                }
            )
            if (
                not writers
                or any(s["status"] != "ok" or not s.get("prompt") for s in writers)
                or view["kind"] != "answer"
            ):
                break
            if i == 0 and log[0]["usage"]["upper_usd"] * len(turns) * 1.3 > CAP / 1e9:
                break
        usage = measurements(
            [s for s in model.samples if s["stage"] in ("writer", "embedding")]
        )
        reserved = sum(r[3] for r in budget.totals()) if paid else 0
        assert reserved <= CAP
        return {
            "bank": "SIMULATED",
            "paid": paid,
            "turns": log,
            "latency_ms": stats([t["ms"] for t in log]),
            "usage": usage,
            "reserved_upper_usd": reserved / 1e9,
            "remaining_usd": (CAP - reserved) / 1e9,
            "projected_inr_min": projection(reserved / 1e9 / len(log))
            if paid
            else None,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    print(json.dumps(smoke(parser.parse_args().paid), indent=2))
