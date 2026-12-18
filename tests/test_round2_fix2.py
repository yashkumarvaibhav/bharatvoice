"""Offline SIMULATED controller and compact retrieval regressions."""

import pytest

from dialogue.questions import split
from tests.test_binding import raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401


@pytest.mark.parametrize(
    "q",
    [
        "I transferred money by RTGS, where did it go and what was deducted?",
        "What penalty was charged on my fixed deposit?",
        "मैंने कल पैसे भेजे, कितने कटे?",
        "मेरी एफडी का जुर्माना कितना था?",
        "Maine IMPS kiya, kitna kata?",
        "Meri FD par penalty kitni thi?",
        "I sent ₹50,000 by NEFT — whose account received it and how much was deducted?",
    ],
)
def test_event(live, monkeypatch, q):  # noqa: F811
    assert all(v.private for v in split(q))
    calls = fake(monkeypatch, [])
    view = live.step(live.cursor, "turn", q)
    assert view["kind"] == "verify" and not calls and not view["sources"], view


def test_published(live, monkeypatch):  # noqa: F811
    public = "what is the published IMPS outward fee for two thousand rupees"
    assert not split(public)[0].private
    fake(
        monkeypatch,
        [
            raw(
                {
                    "type": "public",
                    "question": public,
                    "query": {
                        "family": "transfer",
                        "fact": "fee",
                        "operation": "new",
                        "shared": {
                            "channel": ["imps", "IMPS"],
                            "direction": ["outward", "outward"],
                            "amount": [2000, "two thousand rupees"],
                        },
                    },
                }
            )
        ],
    )
    view = live.step(live.cursor, "turn", "What was deducted and " + public + "?")
    assert (
        view["kind"] == "verify" and "Published" in view["text"] and view["sources"]
    ), view


@pytest.mark.parametrize(
    "q",
    [
        "And the Planet First FD?",
        "What about Green Fixed Deposit?",
        "और ग्रीन एफडी?",
        "Planet First FD में?",
        "Aur AU Planet First ka?",
        "Green FD mein?",
        "And COVID Shield Deposit?",
        "What is the regular FD minimum amount?",
    ],
)
def test_product(monkeypatch, q):
    from tests.test_round2 import run, checked
    from dialogue.call_state import CallState

    state = CallState(
        [("FD rates", "OK"), ("FD tenure", "OK"), ("minimum amount for an FD", "OK")]
    )
    pid = (
        "casa-p949"
        if "regular" in q
        else "casa-t28-6"
        if "COVID" in q
        else "casa-t28-5"
    )
    parts, frame = run(monkeypatch, state, q, "en", [checked(q, "casa-p949")], [pid])
    reply = parts[0].reply
    assert reply.kind == "answer" and {p["id"] for p in reply.citations} == {pid}, (
        reply,
        frame,
    )
    if pid.endswith("5"):
        assert "5,000" in reply.text and "1,000" not in reply.text
