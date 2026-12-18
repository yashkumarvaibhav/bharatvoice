"""Generate only inside a bb31a13 archive with this script copied in."""

import ast
import hashlib
import json
from pathlib import Path

from dialogue import actions, cache_writer, generation, llm, planner, probe, queries
from dialogue.evidence import LANG
from dialogue.recommendations import TEXT
from voice.recognition import PERSON, RETRY
from voice.waiting import library

GOLD = Path("tests/fixtures/legacy_bb31a13.json")


def digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def render():
    out = {}
    for lang in ("en", "hi", "hinglish"):
        data = {
            "caller": "what is a fixed deposit?",
            "planning": True,
            "reply_language": LANG[lang],
        }
        out[lang] = {
            "system": digest(
                [
                    planner.instructions(),
                    queries.instructions(),
                    probe.SYSTEM,
                    probe.COMPACT_SYSTEM,
                    llm.SYSTEM,
                    generation.INSTRUCTIONS,
                ]
            ),
            "whole": digest(cache_writer.messages(probe.prefix(), data)),
            "compact": digest(
                cache_writer.messages(
                    probe.COMPACT_SYSTEM,
                    dict(data, compact="[row] sample", query_state={}),
                )
            ),
            "fixed": digest([RETRY[lang], PERSON[lang], library(lang), TEXT[lang]]),
            "actions": digest(
                [
                    actions.describe(lang, a, "0123", applied=b).text
                    for a in [
                        "unblock",
                        *(
                            verb + "_" + c
                            for verb in ("enable", "disable")
                            for c in ("atm", "pos", "ecom")
                        ),
                    ]
                    for b in (True, False)
                ]
            ),
        }
    return out


def literals(path):
    # Include even short fragments and f-string skeletons from every old
    # renderer. Ignore imports, docstrings and source layout.
    tree = ast.parse(Path(path).read_text())
    if str(path) == "voice/recognition.py":
        tree.body = [n for n in tree.body if isinstance(n, ast.Assign)]
    for node in ast.walk(tree):
        if isinstance(
            node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ) and ast.get_docstring(node, clean=False):
            node.body = node.body[1:]
    return {
        digest(n.value if isinstance(n, ast.Constant) else ast.dump(n))
        for n in ast.walk(tree)
        if isinstance(n, ast.JoinedStr)
        or isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and n.value
        and n.value not in {"en", "hi", "hinglish"}
    }


def test_golden():
    expected = json.loads(GOLD.read_text())
    assert render() == expected["rendered"]
    for path, frozen in expected["literals"].items():
        assert not (missing := set(frozen) - literals(path)), (path, missing)


if __name__ == "__main__":
    paths = [
        p
        for root in ("dialogue", "control", "voice", "app")
        for p in Path(root).glob("*.py")
        if root in ("dialogue", "control")
        or p.name in ("live.py", "speak.py", "waiting.py", "recognition.py")
    ]
    GOLD.write_text(
        json.dumps(
            {
                "rendered": render(),
                "literals": {str(p): sorted(literals(p)) for p in sorted(paths)},
            },
            indent=1,
        )
        + "\n"
    )


def accessibility_baseline():
    # Freeze the original renderer set as well as the regional catalogue.
    paths = [
        "dialogue/answers.py",
        "dialogue/actions.py",
        "dialogue/session.py",
        "dialogue/personal_speech.py",
        "dialogue/recommendations.py",
        "dialogue/cache_writer.py",
        "dialogue/writer.py",
        "dialogue/probe.py",
        "dialogue/planner.py",
        "dialogue/queries.py",
        "app/languages.py",
        "voice/waiting.py",
        "voice/speak.py",
        *map(str, Path("dialogue/indic").glob("*.py")),
    ]
    return {
        "rendered": render(),
        "strings": {p: digest(sorted(literals(p))) for p in sorted(paths)},
    }


def test_default_53103c9():
    assert accessibility_baseline() == json.loads(
        Path("tests/fixtures/default_53103c9.json").read_text()
    )
