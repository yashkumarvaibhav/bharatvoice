from pathlib import Path

import pytest

from app.languages import AGAIN, LANGUAGES, NAMES, REGIONAL
from dialogue.languages import preference


@pytest.mark.parametrize("lang", REGIONAL)
def test_preference(lang):
    assert preference(AGAIN[lang], "en", lang + "-IN", True) == (lang, False)
    assert preference("What about this?", lang, "en", False) == (lang, False)
    assert preference("Please switch to " + NAMES[lang], "hi", None, False) == (
        lang,
        True,
    )
    assert preference("Please speak English", lang, None, False) == ("en", True)
    assert preference("Do not switch to Hindi", lang, None, False) == (lang, False)


def test_script_ambiguity():
    assert preference("नमस्ते", "en", "mr-IN", True) == ("en", False)
    assert preference("नमस्ते", "hi", "hi-IN", True) == ("hi", False)
    assert preference("माझी शिल्लक किती आहे", "en", None, True) == ("en", False)


def test_audit_allowlist():
    assert (
        "language IN (" + ",".join(map(repr, LANGUAGES)) + ")"
        in Path("db/schema.sql").read_text()
    )


@pytest.mark.parametrize("lang", [k for k in REGIONAL if k != "mr"])
def test_unambiguous_script(lang):
    assert preference(AGAIN[lang], "hi", None, True) == (lang, False)


@pytest.mark.parametrize("current", ["hi", "hinglish", "en"])
@pytest.mark.parametrize("tag", [None, "hi", "en"])
def test_markers_require_marathi_tag(current, tag):
    assert preference("माझी शिल्लक किती आहे", current, tag, True) == (current, False)


@pytest.mark.parametrize(
    "text", ["Please speak Marathi", "मराठी में बात करें", "मराठीत बोला"]
)
@pytest.mark.parametrize("first", [True, False])
def test_explicit_marathi(text, first):
    assert preference(text, "hi", "hi", first) == ("mr", True)


@pytest.mark.parametrize("current", ["en", "hi", "hinglish"])
def test_tag_alone_keeps_selected_language(current):
    assert preference("नमस्ते", current, "mr", True) == (current, False)
    assert preference("माझे खाते", current, "mr", False) == (current, False)
