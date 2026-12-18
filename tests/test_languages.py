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
    assert preference("नमस्ते", "en", "mr-IN", True) == ("mr", False)
    assert preference("नमस्ते", "hi", "hi-IN", True) == ("hi", False)
    assert preference("माझी शिल्लक किती आहे", "en", None, True) == ("mr", False)


def test_audit_allowlist():
    assert (
        "language IN (" + ",".join(map(repr, LANGUAGES)) + ")"
        in Path("db/schema.sql").read_text()
    )
