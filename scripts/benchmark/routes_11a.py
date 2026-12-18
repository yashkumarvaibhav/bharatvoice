"""Compare local agenda decisions with 094243f. No network, models or bank."""

import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path
from unittest.mock import patch

BASE = "094243f"
LANG = ("en", "hi", "hinglish")


def read(path):
    return list(map(json.loads, Path(path).read_text().splitlines()))


def inputs():
    for name, file in [
        ("v5", "../logs/eval-v5/val/val-90.jsonl"),
        ("conv", "../logs/eval-conv/val/conv-val.jsonl"),
        ("hard", "../logs/eval-hard/val/hard-val.jsonl"),
        ("hard-conv", "../logs/eval-hard/val/hard-val-as-conv.jsonl"),
        ("grounded", "bench/eval-07b/grounded.jsonl"),
        ("questions", "bench/eval-07b/questions.jsonl"),
        ("development", "bench/eval-07c/development.jsonl"),
        ("original", "bench/eval-v2/original.jsonl"),
        ("new", "bench/eval-v2/new.jsonl"),
        ("journeys", "bench/eval-v2/journeys.jsonl"),
        ("double", "bench/eval-02d/double.jsonl"),
        ("interrupt", "bench/eval-02d/interrupt.jsonl"),
    ]:
        for row in read(file):
            if name == "journeys" and row["journey"] != "info":
                continue
            if "turns" in row:
                turns = [t["say"] for t in row["turns"]]
            elif name == "journeys":
                turns = [t["text"] for t in row["events"] if t["event"] == "turn"]
            elif "utterance" in row:
                turns = [
                    row["utterance"],
                    row["follow_up"],
                    *[t["follow_up"] for t in row.get("additional", [])],
                ]
            else:
                turns = [row.get("question") or row["text"]]
            if (
                name in {"original", "new", "journeys"}
                and row["journey"] not in {"info", "kb"}
                and "KB " not in row.get("expected_answer_source", "")
            ):
                continue
            yield name, row["id"], row["language"], turns
    root = Path("bench/eval-07c")
    for i, q in enumerate((root / "public.txt").read_text().splitlines()):
        yield "public", i + 1, LANG[i // 10], [q]
    for i, fact in enumerate(
        json.loads((root / "public-manifest.json").read_text())["facts"]
    ):
        for lang, q in zip(LANG, fact["forms"], strict=True):
            yield "forms", f"{i + 1}-{lang}", lang, [q]
    for i, line in enumerate(Path("bench/eval-v3/dev.tsv").read_text().splitlines()):
        for lang, q in zip(LANG, line.split("\t")[1:], strict=True):
            yield "dev", f"{i + 1}-{lang}", lang, [q]


def replay(cases):
    from app.contracts import result
    from control.conversation import Conversation
    from dialogue.answers import Reply
    from dialogue.generation import Part
    from dialogue.llm import Model
    from dialogue.questions import split
    from dialogue.session import Session, redact

    def denied(*args, **kwargs):
        raise AssertionError("Unexpected external call")

    output = []
    with patch.object(Model, "connect", denied), patch("socket.socket.connect", denied):
        for _, _, lang, turns in cases:
            session = Session(
                lambda request: result(
                    "CANCELLED" if request.intent == "cancel" else "DENIED_UNVERIFIED"
                ),
                lang,
                today=date(2026, 12, 31),
                provider=Model("openai"),
            )
            session.cascade = True
            plan = Conversation(session)
            for text in turns:
                route = []

                def stub(model, q, language, *args, route=route):
                    route.append("planner")
                    return [
                        Part(
                            item.text, "public", Reply(language, "answer", "SIMULATED")
                        )
                        for item in split(q)
                    ]

                def stop(*args, route=route, plan=plan, lang=lang, **kwargs):
                    route.extend(
                        [
                            (
                                "private" if i.private else "public",
                                i.field,
                                i.topic,
                                i.outcome,
                                i.team,
                            )
                            for i in plan.remaining
                        ]
                    )
                    return Reply(lang, "answer", "SIMULATED")

                with (
                    patch("dialogue.generation.propose", stub),
                    patch.object(plan, "advance", stop),
                ):
                    reply = plan.start(text)
                if not route:
                    route.append((reply.kind, reply.queue))
                if route[0] == "planner":
                    session.public_history.append((redact(text), "SIMULATED"))
                output.append(route)
    return output


def run(cases, root):
    return json.loads(
        subprocess.check_output(
            [sys.executable, "-P", str(Path(__file__).resolve()), "--replay"],
            input=json.dumps(cases),
            text=True,
            cwd=root,
            env={**os.environ, "PYTHONPATH": str(root), "CI": "1"},
        )
    )


def main():
    cases = list(inputs())
    with tempfile.TemporaryDirectory() as temp:
        archive = subprocess.check_output(
            [
                "git",
                "archive",
                BASE,
                "app",
                "dialogue",
                "control",
                "bank",
                "kb",
                "voice",
                "data/kb",
            ]
        )
        subprocess.run(["tar", "-x", "-C", temp], input=archive, check=True)
        baseline = run(cases, Path(temp))
    current = run(cases, Path.cwd())
    keys = [
        (name, f"{key}.{i + 1}", q)
        for name, key, _, turns in cases
        for i, q in enumerate(turns)
    ]
    report = {
        "baseline": BASE,
        "bank": "SIMULATED",
        "turns": len(keys),
        "sets": dict(Counter(name for name, _, _ in keys)),
        "differences": [],
    }
    for (source, key, q), old, new in zip(keys, baseline, current, strict=True):
        if old != new:
            report["differences"].append(
                {"source": source, "turn": key, "baseline": old, "current": new}
            )
    print(json.dumps(report, indent=2))
    reviewed = Path("bench/results-11a/fix1/routes.json")
    if not reviewed.exists() or json.loads(reviewed.read_text()) != report:
        raise SystemExit("Review all route changes against the caller requests")


if __name__ == "__main__":
    if "--replay" in sys.argv:
        print(json.dumps(replay(json.load(sys.stdin))))
    else:
        main()
