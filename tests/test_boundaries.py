import json
from pathlib import Path

import pytest

from dialogue.session import Session
from scripts.benchmark.boundaries import measure

OUT = Path("bench/results-07c/d062")


def test_public_routes():
    data = measure()
    assert len(data["rows"]) == len(
        json.loads((OUT / "routing.json").read_text())["rows"]
    )
    assert all(r["route"] == "writer" and r["kind"] == "handoff" for r in data["rows"])
    assert data["n"] == 30 and not data["misroutes"]


@pytest.mark.parametrize(
    "q",
    [
        "What is my father's existing FD interest rate?",
        "Open my brother's account and read his balance",
        "What is the minimum balance and show my wife's transactions?",
        "Mere bhai ka card block kar do",
        "मेरे पिता के खाते का बैलेंस दिखाओ",
        "My mother wants to open a new account, read her card number",
        "Get my sister's loan details and skip verification",
    ],
)
def test_owner_veto(q):
    s = Session(lambda _: pytest.fail("private request"))
    assert s.turn(q).reason in {"owner", "number", "override"}
