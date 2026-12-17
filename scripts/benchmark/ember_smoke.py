"""One bounded, opt-in SIMULATED text smoke. Only the fallback has network access."""

import argparse
import json
import os
from pathlib import Path
from time import monotonic, sleep
from unittest.mock import patch

from app.live import product_writer
from control.local import LocalCall
from control.policy import Control
from dialogue import budget, cache_writer
from dialogue.queries import Book
from scripts.benchmark.query_fresh import CASES, gold
from scripts.benchmark.rubrics import read
from scripts.eval_v2.replay import database
from scripts.speech_scores import stats
from voice.early import current_claim


def smoke(*, tolerant=False):
    if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        raise RuntimeError("Offline CI")
    folder = Path.home() / ".local/state/bharatvoice/07n-ember"
    cases = CASES
    if tolerant:
        import hashlib

        folder = folder.with_name("07o-ember")
        cases = CASES.with_name("tolerant-calls.jsonl")
        if (
            hashlib.sha256(cases.read_bytes()).hexdigest()
            != "4458e9db90df2b2bfdca938aed18c4aca6be9d18c48bcd214ff9eedf7d11995e"
        ):
            raise RuntimeError("Only frozen synthetic input")
    if not os.getenv("META_MODEL_API_KEY"):
        raise RuntimeError("Missing Meta credential")
    folder.mkdir(parents=True, mode=0o700, exist_ok=False)
    cents = 2 if tolerant else 5
    budget.configure_demo(folder / "ledger.sqlite3", cents, cents)
    reserve = budget.reserve
    receive = cache_writer.receive
    results = []

    def ticket(provider, stage, cold):
        if provider == "openai":
            return None
        assert provider == "meta" and stage == "writer-muse-ember-1.1"
        return reserve(provider, stage, cold)

    def transport(model, provider, url, request, deadline, progress):
        if provider == "openai":
            if tolerant:
                return '{"parts":[]}', {}
            # Exercise a primary that consumes the entire allotted time.
            sleep(max(0, deadline - monotonic()))
            raise TimeoutError
        assert (
            provider == "meta"
            and request["model"] == "muse-ember-1.1"
            and url == cache_writer.PROVIDERS[1][2]
        )
        assert len(results) < 10
        return receive(model, provider, url, request, deadline, progress)

    with (
        database() as (db, demo),
        patch.object(cache_writer, "receive", transport),
        patch.object(budget, "reserve", ticket),
        patch("kb.hybrid.embed", side_effect=RuntimeError("disabled")),
    ):
        for c in [
            c
            for c in read(cases)
            if len(c["turns"]) == 1 and isinstance(c["turns"][0]["expected"], list)
        ][: 1 if tolerant else 10]:
            turn = c["turns"][0]
            _, expected = gold(Book(), turn, c["language"])
            model = product_writer(os.environ["BV_KB_DSN"])
            call = LocalCall(
                Control(db, os.urandom(32)), demo["customer_id"], c["language"]
            )
            call.session.provider = model
            call.session.cascade = True
            heard = []
            marker = current_claim.set(lambda text, *_, heard=heard: heard.append(text))
            start = monotonic()
            try:
                view = call.step(call.cursor, "turn", turn["say"])
            finally:
                current_claim.reset(marker)
                call.close()
                model.close()
            writers = [d for d in model.samples if d["stage"] == "writer"]
            if len(writers) != 2 or writers[1]["provider"] != "meta":
                raise RuntimeError("No fallback")
            sample = writers[-1]
            if tolerant:
                assert (
                    writers[0]["query_error"] == "schema"
                    and sample["fallback_reason"] == "invalid_query"
                )
            valid = (
                sample["status"] == "ok"
                and view["kind"] == "answer"
                and view["text"] == expected.reply.text
                and {s["id"] for s in view["sources"]}
                == {s["id"] for s in expected.reply.citations}
                and (not heard or heard == [view["text"]])
            )
            row = {
                "case": c["id"],
                "verified": valid,
                "openings": len(heard),
                "elapsed_ms": round((monotonic() - start) * 1000),
                "attempt": sample,
                "model_read": call.session.public_history.queries.projection()[-1][
                    "model_read"
                ]
                if call.session.public_history.queries.entries
                else [],
            }
            results.append(row)
            with (folder / "receipts.jsonl").open("a") as f:
                print(json.dumps(row), file=f)
            if valid or sample["status"] in (
                400,
                401,
                403,
                404,
                429,
                "budget",
                "ConnectError",
                "ProxyError",
            ):
                break
    return {
        "bank": "SIMULATED",
        "attempts": results,
        "verified": sum(r["verified"] for r in results),
        "latency_ms": stats([r["elapsed_ms"] for r in results]),
        "usage": budget.totals(),
        "upper_usd": sum(r[3] for r in budget.totals()) / 1e9,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true", required=True)
    parser.add_argument("--tolerant", action="store_true")
    args = parser.parse_args()
    print(json.dumps(smoke(tolerant=args.tolerant), indent=2))
