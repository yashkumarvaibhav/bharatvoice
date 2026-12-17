"""SIMULATED public product checks with synthetic writer proposals."""

import pytest

from tests.test_binding import draft, raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401


@pytest.mark.parametrize(
    "lang,q",
    [
        ("en", "Do hospital employees get a personal loan rate discount?"),
        ("hi", "कंपनी के कर्मचारी को पर्सनल लोन में छूट है?"),
        ("hinglish", "Personal loan par staff discount kitna hai?"),
        ("en", "What is the health insurance waiting period for surgery?"),
        ("hi", "बीमा में प्रतीक्षा अवधि कितनी है?"),
        ("hinglish", "Insurance mein kitna wait karna padega?"),
    ],
)
def test_no_substitution(live, monkeypatch, lang, q):  # noqa: F811
    live.session.language = lang
    fake(monkeypatch, [raw(draft(q, "rates-5-0-4:1"))])
    v = live.step(live.cursor, "turn", q)
    assert (
        not v["sources"]
        and v["team"]
        and ("प्रकाशित" if lang == "hi" else "published terms") in v["text"]
    ), v["text"]
