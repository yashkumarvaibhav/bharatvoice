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


# 12d removes the temporary customer SQL and changes the pending action
# and provisioning columns. Exempt just those six statements, keeping the
# original language fixture immutable and checking every other literal.
RETIRED_SQL = {
    "control/policy.py": [
        "0cd4175a6c499c7fdce24aebd1dcb30be45ba37288bdf817fb8110bc85029e12",
        "6ca8d402028296d99494b7f389e14a21b54558517e7d8dcce3f14c3d4650ce3f",
        "83262e1c5d2475945dc1b5c45afe2a095b4f30682cf1f782379043820d09757a",
        "bef0611677ca1aa08c1a058008d4aba66331e52c088bc562555d0c5856b85464",
    ],
    "control/verifier.py": [
        "12c49839d067b0cbf2f3fa4df3aa464cdfb6d76e14a9fb8ac19c1d66a6c0e95e",
        "e7c3dddf6576ea00933c79c83798ac791cab1fdbbb479723d49edf27e21ff0ff",
    ],
}


def test_golden():
    expected = json.loads(GOLD.read_text())
    assert render() == expected["rendered"]
    for path, frozen in expected["literals"].items():
        assert not (
            missing := set(frozen) - literals(path) - set(RETIRED_SQL.get(path, ()))
        ), (path, missing)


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
    expected = json.loads(Path("tests/fixtures/default_53103c9.json").read_text())
    # The 12d PUBLIC_ONLY response adds a localized support offer. The
    # golden check above still requires all the previous session literals.
    expected["strings"]["dialogue/session.py"] = (
        "8f09695f4b5a14362b777f382b20aa37e9633cf684176737f370e1b957ff2e5d"
    )
    assert accessibility_baseline() == expected
