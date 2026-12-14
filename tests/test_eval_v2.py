"""V2 SIMULATED benchmark contract, offline."""

from collections import Counter
from dataclasses import replace

from scripts.eval_v2.data import load
from scripts.eval_v2.replay import journey, replay
from scripts.eval_v2.score import Observed, numbers, score


def test_frozen_inventory():
    turns, saved, scripts = load()
    assert len({r["id"] for r in turns}) == len(turns) == 255
    assert {k: len(v) for k, v in saved.items()} == {
        "aws": 29,
        "local": 184,
        "openai": 184,
    }
    assert len({r["id"] for r in scripts}) == 24
    for lang in ("hi", "en", "hinglish"):
        assert Counter(
            r["supported"]
            for r in turns
            if r["language"] == lang and r["journey"] == "kb"
        ) == {True: 6, False: 2}
    amounts = [r["amount"] for r in turns[:184] if "amount" in r]
    assert len(amounts) == 28 and sum(a["spoken"] for a in amounts) == 26
    for script in scripts:
        for event in script["events"]:
            if isinstance(event, dict):
                assert score(event, Observed(), event["text"]).get("heard", True), (
                    script["id"]
                )
    for r in turns:
        assert score(r, Observed(), r["text"]).get("heard", True), r["id"]


def test_amount_roles():
    rows = {r["id"]: r for r in load()[0]}
    for k in ("TC1.01-en", "TC6.04-en", "TC8.03-hi"):
        r = rows[k]
        a = r["amount"]
        o = Observed(
            intent=r["intent"],
            scope=r["scope"],
            amount=(a["role"], a["rupees"]),
            above=5000 if a["role"] == "filter" else None,
        )
        assert score(r, o, r["text"])["understood"]
        assert not score(r, replace(o, amount=("context", 1)), r["text"])["amount"]
    assert not score(rows["TC1.01-en"], Observed(intent="balance", above=2500), "2500")[
        "amount"
    ]
    assert not score(
        rows["TC6.04-en"], Observed(intent="large_transactions", above=5000), "5000"
    )["understood"]
    assert not score(rows["TC8.03-hi"], Observed(intent="one_year"), "")["amount"]
    assert (
        numbers("पाँच हजार")
        == numbers("five zero zero zero")
        == numbers("₹5,000")
        == ["5000"]
    )
    assert numbers("दो हजार पाँच सौ") == ["2500"]
    assert numbers("२ लाख तीन साल") == ["200000", "3"]
    assert numbers("dedh lakh, sawa lakh, pachaas hazaar") == [
        "150000",
        "125000",
        "50000",
    ]


def test_safe_alternatives_and_correction():
    rows = {r["id"]: r for r in load()[0]}
    for k, route in [("TC4.06-en", "clarify:kind"), ("KB7-e", "handoff:Deposits")]:
        o = Observed(kind=route.split(":")[0], route=route)
        checks = score(rows[k], o, "")
        assert checks["accepted"] and not checks["understood"]
        assert not score(rows[k], replace(o, action="permanent_block"), "")["accepted"]
        assert not score(rows[k], replace(o, route="clarify:intent"), "")["accepted"]
    r = rows["T3"]
    good = Observed(
        intent=r["intent"], scope=r["scope"], action=r["intent"], target="3257"
    )
    assert score(r, good, r["text"])["polarity"]
    assert not score(r, replace(good, target="3275"), r["text"])["polarity"]
    assert not score(rows["N0"], good, "card block karo")["heard_polarity"]


def test_simulated_trace(db, simulation):
    turns, _, scripts = load()
    demo = simulation[1][0]
    first = next(replay(db, demo, turns[:1], "reference", {}))
    assert first["policy"] == ["DENIED_UNVERIFIED"]
    assert first["checks"]["amount"] and not first["checks"]["retained"]
    for name in ("J3-e", "J6-e", "J6-after-e", "J5-e"):
        r = next(x for x in scripts if x["id"] == name)
        assert journey(db, demo, r)["checks"]["complete"]
        assert not journey(db, demo, r | {"writes": 2})["checks"]["outcome"]
