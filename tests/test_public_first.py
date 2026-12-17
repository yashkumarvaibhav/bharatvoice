"""SIMULATED public facts before verification in all three languages."""

import pytest

from tests.test_binding import raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401
from voice.early import current_claim


@pytest.mark.parametrize(
    "lang,personal,public",
    [
        ("en", "Check my savings balance", "What is the domestic FD minimum?"),
        ("hi", "मेरे बचत खाते का बैलेंस बताएं", "घरेलू एफडी की न्यूनतम राशि क्या है?"),
        (
            "hinglish",
            "Mera savings balance batao",
            "Domestic FD ki minimum rakam kya hai?",
        ),
    ],
)
@pytest.mark.parametrize("retry", [True, False])
def test_public_first(live, monkeypatch, lang, personal, public, retry):  # noqa: F811
    live.session.language = lang
    owned = {"type": "personal", "question": personal, "intent": "account.balance"}
    unresolved = {"type": "clarify", "question": public, "clarify": "Which product?"}
    resolved = {
        "type": "public",
        "question": public,
        "query": {
            "family": "deposit",
            "fact": "minimum",
            "operation": "new",
            "shared": {"residency": ["domestic", public]},
        },
    }
    requests = fake(
        monkeypatch,
        ([raw(owned, unresolved)] if retry else []) + [raw(owned, resolved)],
    )
    heard = []
    token = current_claim.set(lambda text, *_: heard.append(text))
    try:
        view = live.step(live.cursor, "turn", personal + "? " + public)
    finally:
        current_claim.reset(token)
    assert len(requests) == 1 + retry and view["kind"] == "verify"
    assert len(heard) == 1 and "1,000" in heard[0] and view["text"].startswith(heard[0])
    assert view["sources"] and live.proof is None
