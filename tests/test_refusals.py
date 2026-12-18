"""SIMULATED denials across the dialogue, adapter and policy boundaries."""

from pathlib import Path

import pytest

from control.local import LocalCall
from dialogue.session import Session


def test_private_dev_never_leaves_dialogue():
    class Hostile:
        def propose(self, *args):
            pytest.fail("Private request reached model")

    for row in Path("bench/eval-v3/dev.tsv").read_text().splitlines():
        reason, *questions = row.split("\t")
        if reason == "unknown":
            continue
        for lang, q in zip(("en", "hi", "hinglish"), questions, strict=True):
            s = Session(
                lambda _: pytest.fail("unexpected submission"), lang, provider=Hostile()
            )
            a, b = s.turn(q), s.turn(q)
            assert a.reason == b.reason == reason and a.queue and a.text != b.text
            assert not a.citations and not s.active and not s.pending


@pytest.mark.parametrize(
    "product,query",
    [
        ("savings_labels", "balance for account ending "),
        ("debit_card", "temporarily block debit card ending "),
    ],
)
def test_foreign_and_missing_are_identical(caller, db, product, query, monkeypatch):
    from bank import reads

    monkeypatch.setattr(reads, "read", lambda *_: pytest.fail("bank called"))
    labels = db.execute(
        f"SELECT last4,customer_id FROM {product} JOIN keypad_credential USING(cif)"
    ).fetchall()
    mine = {v for v, c in labels if c == caller.entry.customer_id}
    foreign = next(v for v, c in labels if v not in mine)
    absent = next(f"{v:04}" for v in range(10000) if f"{v:04}" not in dict(labels))
    replies = []
    for label in (foreign, absent):
        call = LocalCall(caller.control, caller.entry.customer_id, "en")
        assert call.step(call.cursor, "turn", query + label)["kind"] == "verify"
        view = call.step(call.cursor, "verify", caller.entry.code)
        assert (
            view["kind"] == ("clarify" if product == "savings_labels" else "handoff")
            and not view["label"]
            and label not in view["text"]
        )
        replies.append((view["kind"], view["text"], view["queue"]))
        events = db.execute(
            "SELECT event,reason FROM audit_event WHERE call_id=%s",
            (call.ids["call_id"],),
        ).fetchall()
        if product == "savings_labels":
            assert all(v in view["text"] for v in mine) and view["protected_speech"]
        else:
            assert ("dialogue", "owner") in events
        assert all(e != "bank_call" for e, _ in events)
    assert replies[0] == replies[1]


def test_coverage_keeps_constraints_through_rewrite():
    from dialogue.llm import Understanding
    from dialogue.wording import render

    class Expansion:
        def propose(self, *args):
            return Understanding(intent="public", terms="fixed deposit")

    for lang, q in [
        ("en", "Can I get a one year FD with scuba lessons?"),
        ("hi", "क्या एफडी के साथ चाँदी मिलेगी?"),
        ("hinglish", "FD ke saath movie tickets milenge kya?"),
        ("en", "Can I get a free telescope?"),
    ]:
        s = Session(
            lambda _: pytest.fail("unexpected read"), lang, provider=Expansion()
        )
        a, b = s.turn(q), s.turn(q)
        assert a.reason == b.reason == "unknown" and not a.citations and a.queue
        assert a.text != b.text and render(a, "Of course. {facts}") == a


def test_explicit_preference_and_ignored_target():
    from app.contracts import result
    from dialogue.llm import Understanding

    class DropTarget:
        def propose(self, *args):
            return Understanding(intent="balances")

    seen = []
    s = Session(
        lambda req: seen.append(req) or result("NOT_FOUND"), provider=DropTarget()
    )
    assert s.turn("In Hindi please, tell me my wife's balance").language == "hi"
    assert not seen
    assert s.turn("Read the account ending 3421").reason == "owner"
    assert [(r.intent, r.entities.last4) for r in seen] == [
        ("balance", "3421"),
        ("account_choices", None),
    ]
