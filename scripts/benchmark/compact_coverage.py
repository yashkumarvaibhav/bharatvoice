"""Offline evidence availability on allowed SIMULATED validation inputs only."""

import json
import os
from collections import Counter
from pathlib import Path

import psycopg

from dialogue.cache_writer import messages, public_only
from dialogue.call_state import CallState
from dialogue.evidence import LANG
from dialogue.probe import COMPACT_SYSTEM
from dialogue.routing import public_followup
from kb.compact import check_index, search
from scripts.benchmark import probe_validation as validation
from scripts.benchmark.rubrics import read
from scripts.speech_scores import stats


def run(db, name, encode):
    counts = Counter()
    sizes = []
    misses = []
    for case in read(Path("../logs") / validation.FILES[name]):
        state = CallState()
        for pos, turn in enumerate(case.get("turns", [case]), 1):
            if turn.get("keypad"):
                continue
            if "turns" in case:
                required = [e["passages"] for e in turn["expect"] if e.get("passages")]
            else:
                required = (
                    [case["passages"], *case.get("alt_passages", [])]
                    if case.get("route") == "answer"
                    else []
                )
            q = public_only(turn.get("say", turn.get("question")), planning=True)
            shown = []
            if q:
                data = {
                    "caller": q,
                    "planning": True,
                    "conditions": state.apply(q),
                    "followup": public_followup(q, state),
                    "history": list(state),
                    "reply_language": LANG[case["language"]],
                }
                data["compact"], shown = search(db, data)
                payload = messages(COMPACT_SYSTEM, data)
                sizes.append(len(encode(json.dumps(payload, ensure_ascii=False))))
                state.append((q, ""))
            if not required:
                continue
            counts["applicable"] += 1
            ok = (
                all(set(g) & set(shown) for g in required)
                if "turns" in case
                else any(set(g) <= set(shown) for g in required)
            )
            counts["covered"] += int(ok)
            counts["all_ids"] += int(
                all(set(g) <= set(shown) for g in required) if "turns" in case else ok
            )
            if not ok:
                misses.append([case["id"], pos])
    return {
        **counts,
        "misses": misses,
        "serialized_tokens": stats(sizes)
        | {"max": max(sizes), "over_6000": sum(n > 6000 for n in sizes)},
    }


def main():
    import tiktoken

    enc = tiktoken.get_encoding("o200k_base")
    with psycopg.connect(os.environ["BV_KB_DSN"]) as db:
        check_index(db)
        report = {k: run(db, k, enc.encode_ordinary) for k in ("singles", "hard")}
    print(
        json.dumps(
            {
                "bank": "SIMULATED",
                "encoding": enc.name,
                "history": "prior caller only",
                **report,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
