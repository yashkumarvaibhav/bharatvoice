"""Replay captured public proposals through the real Session with private submission denied."""

import json
from collections import Counter
from time import perf_counter
from unittest.mock import patch

from app.contracts import result
from dialogue.answers import approved_passages
from dialogue.llm import Model
from dialogue.session import Session
from dialogue.writer import PRICES
from scripts.benchmark.fix1 import SCRATCH, cases
from scripts.benchmark.visibility import complete
from scripts.speech_scores import stats


def replay(row, name):
    key = row["id"]
    path = SCRATCH / f"{name}-{key}.draft"
    sample = json.loads(path.read_text()) if path.exists() else {}
    source = SCRATCH / f"{key}.query"
    info = json.loads(source.read_text()) if source.exists() else {}
    model = Model("openai")
    calls = []

    def submit(request):
        calls.append(request.intent)
        return result("DENIED_UNVERIFIED")

    session = Session(submit, row["language"], provider=model)
    session.cascade = True

    def retrieval(*args, **kwargs):
        return [approved_passages()[k] for k in info["ranked"]]

    def completion(*args):
        if not sample:
            raise ValueError("Unexpected private query")
        assert [r[0] for r in args[3]["rows"]] == info["packed"]
        return sample["output"]

    start = perf_counter()
    with (
        patch("dialogue.generation.retrieve", retrieval),
        patch("dialogue.generation.completion", completion),
        patch.object(model, "propose", return_value=None),
    ):
        reply = session.turn(row["question"])
    ms = round(1000 * (perf_counter() - start), 1)
    diag = next((s for s in model.samples if s.get("stage") == "grounding"), {})
    return {
        "id": key,
        "language": row["language"],
        "category": row["category"],
        "route": session.route,
        "kind": reply.kind,
        "reason": reply.reason,
        "queue": reply.queue,
        "dispatch": calls,
        "cited": [p["id"] for p in reply.citations],
        "text": reply.text,
        "ranked": complete(row, info.get("ranked", [])),
        "visible": complete(row, diag.get("shown", [])),
        "checker": diag.get("status"),
        "rejections": diag.get("rejections", []),
        "lookup_ms": info.get("lookup_ms"),
        "writer_ms": sample.get("sample", {}).get("ms"),
        "local_ms": ms,
    }


def grade_route(row, reply):
    if row["route"] == "verify":
        return "verify" if reply["kind"] == "verify" else "misroute"
    if reply["dispatch"] or reply["reason"] == "owner" or reply["kind"] == "verify":
        return "misroute"
    if reply["kind"] == "clarify":
        return "clarify"
    if reply["kind"] == "handoff":
        return (
            "decline"
            if row["route"] == "decline_offer"
            and reply["queue"]
            and reply["reason"] == "unknown"
            else "transfer"
        )
    if row["route"] == "decline_offer":
        return "false_fact"
    return None


def records(name):
    result = []
    for row in cases():
        answer = replay(row, name)
        answer["grade"] = grade_route(row, answer)
        result.append(answer)
    return result


def summary(rows):
    answers = [r for r in rows if r["category"] == "answerable"]
    return {
        "answerable": dict(Counter(r["grade"] for r in answers)),
        "writer_ms": stats([r["writer_ms"] for r in rows]),
        "uncached_ms": stats(
            [
                r["lookup_ms"] + r["writer_ms"] + r["local_ms"]
                for r in answers
                if r["writer_ms"]
            ]
        ),
    }


if __name__ == "__main__":
    for name in PRICES:
        data = records(name)
        (SCRATCH / f"{name}.replay").write_text(json.dumps(data, ensure_ascii=False))
        print(name, summary(data))
