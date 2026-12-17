"""SIMULATED product-path regressions using synthetic caller turns."""

import pytest
from tests.test_binding import raw
from tests.test_cache_stream import fake
from tests.test_live_correctness import live  # noqa: F401
from tests.test_public_completion import gap


@pytest.mark.parametrize(
    "q,labels",
    [
        (
            "If someone sends me money by IMPS or NEFT, what are the inward charges in both?",
            ["IMPS", "NEFT", "Nil"],
        ),
        ("आईएमपीएस और एनईएफटी से पैसे मिलने पर शुल्क?", ["IMPS", "NEFT"]),
        ("IMPS aur NEFT inward ka charge?", ["IMPS", "NEFT"]),
        ("Is the second cheque return the same as the first?", ["500", "550"]),
        ("पहली और दूसरी चेक वापसी का शुल्क?", ["500", "550"]),
        ("Outward cheque return ka charge?", ["100", "200"]),
        ("Savings cheque return fee?", ["200", "500", "550"]),
        ("NEFT charges?", ["Nil", "₹ 2", "₹ 10"]),
    ],
)
def test_options(live, monkeypatch, q, labels):  # noqa: F811
    fake(monkeypatch, [raw(gap(q))])
    view = live.step(live.cursor, "turn", q)
    assert (
        view["kind"] == "answer"
        and view["sources"]
        and all(x in view["text"] for x in labels)
    ), view["text"]
