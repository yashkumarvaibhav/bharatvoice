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


# 12-banking changes these specific parser patterns and replaces the
# three card inventory templates with scoped cancellation replies. Pin
# the entire revised literal sets in addition to checking the old fixtures.
BANKING_LITERALS = {
    "control/capabilities.py": (
        "802d08b7baf594c1aaefb1957c79b9b5b7817e6137d17ac6b0d8fd4d5735d78d",
        {
            "ad23927cec015550faa3b4adeedda376ccc16e732701b82eacab4e3f735c4eff",
        },
    ),
    # 13c expands multilingual transaction nouns and adds counted history replies.
    "dialogue/history.py": (
        "7128feaae17eeb1046f885f1e7b40bff9ee4ef09341777934c624d58841b0f5a",
        {
            "fa976ce178036877083ffb60cf6b88c0850d2dec27baa8cf68166bb97baad7ee",
            "8c08f0f6c89d683f4fc2b0e8e5d8b4be7849bfba19e4ccdf93eb1fe812134a0b",
            "c5ea9e32ed48d6eb9c495c4a2d6d374acfc915a1257aa7f082fb6a91aaaf76c8",
        },
    ),
    "dialogue/personal.py": (
        "0e0813b448e6ca358262eb98431566bbd80f40f17ffa4adc6bd889f94f9e18df",
        {
            "5390112a0f6307a7acd01e76d7936b564a08c8ec907af78b7c49ed917501a9de",
            "03ce494633b4d6caccea028a23ebab2b25ebc7c96ec95b3a4234051f84500ab5",
            "fe9845f1afeb0145a1d36c71be10268dff586abdb20f3675b4bf6cd50b8ec61f",
        },
    ),
    "dialogue/session.py": (
        "359cbbf6de90feca65f74a25ec55c0744d916e09ee08a2d83791f430ef51df4d",
        {
            "b8afd601cf1a59c4da5984d91c662ace561d819dc3131cefa3d38846bea7e97a",
            "13e50e2e1a90abc4d10597709d3dd4ec334e5fcfbebaed74a2cabb25a1003892",
            "a8341401f8aff8b41170fd858f9dc0c040b4edf34dd62c19cd51d9c2f58762db",
            "5e324451ed404d934a3ed6e3cc2037b79aa29c0a7e79f3246c1e3572c77d481a",
            "0a240a06594ec0daafbca1ffdfb760d39f8ce1a420e2eea381676f547a0cbdca",
            "1c18f1140988ab528d53c0879c22726aef136a929a0a42bec05e16086fe88e5c",
            "3aa92310af2e43b5403caba8b18d75496303663239b3b51c0ed413b08cab2b20",
            "1d1b1007ae6deae366c30390bf4d9f921d435c9789594a825fb6612320d339d1",
            "a5e5b11f34182de2a7c54d46b3f148184937c04a71cab1ba0a4780f90072c7f3",
            "b495e0bd5e6949eca8bbeeecb0a0b31f2d5324ee61b8140f93d2150d5158f907",
        },
    ),
}


def test_golden():
    expected = json.loads(GOLD.read_text())
    assert render() == expected["rendered"]
    for path, frozen in expected["literals"].items():
        actual = literals(path)
        missing = set(frozen) - actual - set(RETIRED_SQL.get(path, ()))
        if path in BANKING_LITERALS:
            revised, retired = BANKING_LITERALS[path]
            assert digest(sorted(actual)) == revised, path
            assert missing == retired, path
        else:
            assert not missing, (path, missing)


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
    # Includes the 12d PUBLIC_ONLY offer and scoped block cancellation.
    expected["strings"]["dialogue/session.py"] = BANKING_LITERALS[
        "dialogue/session.py"
    ][0]
    # 12-regional-text adds Gujarati and Punjabi request patterns after the NEG fix.
    expected["strings"]["dialogue/indic/caller.py"] = (
        "793b00f8757d0d3bde47bd97cbca0dab9c611ac93e6ecef8c2ea51aace807de2"
    )
    assert accessibility_baseline() == expected
