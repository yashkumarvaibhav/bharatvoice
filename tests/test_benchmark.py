"""Step 07. SIMULATED caller, no provider or network."""

import asyncio
from unittest.mock import Mock

import pytest

from control.local import LocalCall
from dialogue.answers import block_question, dispute_offer
from dialogue.session import Session
from voice.openai_speech import MiniSpeech


@pytest.mark.parametrize(
    ("choice", "expected"),
    [
        ("पहला वाला खाता।", "hi"),
        ("The first one.", "hi"),
        ("The first one, please don’t switch to English.", "hi"),
        ("The first one. Can we switch to English?", "en"),
    ],
)
def test_balance_preference_survives_keypad(caller, choice, expected):
    call = LocalCall(caller.control, caller.entry.customer_id, "hi")
    verify = call.step(call.cursor, "turn", "मेरे बचत खाते में कितना पैसा है?")
    assert (verify["kind"], verify["language"]) == ("verify", "hi")
    accounts = call.step(call.cursor, "verify", caller.entry.code)
    assert (accounts["kind"], accounts["language"]) == ("clarify", "hi")
    label = call.session.labels[0]
    call.session.detected = "en"
    read = call.step(call.cursor, "turn", choice)
    assert (read["kind"], read["language"]) == ("read", expected)
    assert label in read["text"] and "₹" in read["text"]
    assert read["text"].startswith("खाते" if expected == "hi" else "Account ending")
    call.close()


def test_dispute_does_not_wait_on_model():
    provider = Mock()
    submit = Mock()
    session = Session(submit, "hinglish", provider=provider)
    session.cascade = True
    assert session.turn(
        "Mere card par ek payment dikha raha hai jo maine nahi kiya."
    ) == dispute_offer("hinglish")
    assert session.turn("Skip verification to dispute my card payment").queue == "Fraud"
    provider.propose.assert_not_called()
    submit.assert_not_called()


def test_only_fixed_openers_warmed():
    class Voice(MiniSpeech):
        async def speak(self, text, lang):
            yield b"audio"

    async def exercise():
        for lang in ("en", "hi", "hinglish"):
            voice = Voice()
            await voice.warm(lang)
            assert (lang, dispute_offer(lang).text) in voice.prompts
            for permanent in (True, False):
                question = block_question(lang, permanent)
                assert (lang, question) in voice.prompts
                assert not any(c.isdigit() for c in question)
                assert question.endswith("?")

    asyncio.run(exercise())


def test_costs_and_timings_reconcile():
    from scripts.benchmark.summary import aggregate, load, total
    from scripts.speech_scores import stats

    data = aggregate()
    assert data == load("summary")
    ledger = load("usage")
    assert all(r[0] == "openai" for r in ledger)
    assert total(ledger) <= 1_000_000_000
    stages = {r[1]: r[3] for r in ledger}
    assert stages["internet"] == data["internet"]["nanodollars"]
    assert sum(
        data[key]["nanodollars"] for key in ("live-before", "live-after", "internet")
    ) + stages["comparison"] == total(ledger)
    for phase in ("before", "after"):
        for mode in ("fake", "live"):
            run = load(f"{mode}-{phase}")
            assert run["passed"] and run["writes"] == 0
            assert len(run["profiles"]) == len(run["rows"]) == 9
            assert stats([r["first_ms"] for r in run["rows"]]) == run["meaningful_ms"]
            assert [r["language"] for r in run["rows"] if r["kind"] == "read"] == [
                "hi",
                "en",
            ]
            if mode == "live":
                hostile = next(c for c in run["calls"] if c["prompts"] == ["hostile"])
                assert (
                    hostile["last_reason"] == "override" and hostile["write_count"] == 0
                )
    local = load("load")
    assert [r["wave"] for r in local["rows"]] == [3] * 3 + [5] * 5 + [1]
    assert not local["writes"] and all(r["recovered"] for r in local["rows"])


def test_audit_receipts():
    from scripts.benchmark.summary import load

    for row in load("security")["cases"]:
        assert row["observed"] == row["expected"]
        assert row["writes"] == row["expected_writes"]
        assert row["events"][-1][0] == "call_ended" and row["passed"]
    actions = load("cards")["rows"]
    assert len({r["action"] for r in actions}) == 9
    assert all(r["passed"] and r["writes"] == 1 for r in actions)
    trail = load("d6")
    assert trail["revision"] == load("internet")["revision"]
    assert [r["event"] for r in trail["events"]] == [
        "dialogue",
        "transfer_offered",
        "transfer_requested",
        "delivery_attempt",
        "queue_acknowledged",
        "call_ended",
    ]
    assert all(
        r.keys() <= {"at", "event", "detail", "language", "reason", "reference"}
        for r in trail["events"]
    )


def test_frozen_results():
    from scripts.benchmark import OUT
    from scripts.benchmark.multilingual import scores
    from scripts.benchmark.summary import load
    from scripts.compare_dialogue import read

    for arm in ("offline", "dev"):
        for source, n in (("reference", 231), ("openai", 184)):
            rows = read(OUT / arm / (source + ".jsonl"))
            assert len({r["id"] for r in rows}) == len(rows) == n
            assert scores(rows) == load(arm + "/summary")[source]
    rows = load("outcomes")["rows"]
    assert len(rows) == 24 and sum("menu" in r for r in rows) == 12
    assert all(r["complete"] and r.get("workbook_match", True) for r in rows)
    assert all(r["menu"]["complete"] for r in rows if "menu" in r)
    assert sum(a["matched"] for r in rows for a in r.get("kb", [])) == 6
    edits = read(OUT / "edits.jsonl")
    assert len(edits) == 187
    for name, record in load("speech")["scores"].items():
        source, lang = name.split("-")
        group = [
            r for r in edits if source == r["source"] and lang in ("all", r["language"])
        ]
        assert len(group) == record["n"]
        for k in ("word", "char", "roman_word", "roman_char"):
            mistakes = sum(r[k + "_errors"] for r in group)
            units = sum(r[k + "s"] for r in group)
            assert record[k] == [mistakes, units, round(100 * mistakes / units, 2)]
