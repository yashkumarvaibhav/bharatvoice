"""SIMULATED deterministic checks over the product adapter and workbook seed."""

import os
import re
from time import perf_counter

from control.local import LocalCall
from control.policy import Control
from dialogue.indic import phrases as p
from dialogue.personal_speech import number
from scripts.benchmark.indic_cases import (
    BALANCE,
    BLOCK,
    DECLINE,
    FIRST,
    REFUSE,
    TRANSFER,
)

JOURNEYS = {
    "balance": BALANCE,
    "decline": DECLINE,
    "refuse": REFUSE,
    "transfer": TRANSFER,
    "block": BLOCK,
}


def journey(db, demo, model, lang, name):
    customer = demo["customer_id"]
    account, amount = db.execute(
        "SELECT last4,balance FROM savings_labels JOIN keypad_credential USING(cif) WHERE customer_id=%s AND slot=1",
        (customer,),
    ).fetchone()
    card, card_id = db.execute(
        "SELECT last4,card_id FROM debit_card JOIN keypad_credential USING(cif) WHERE customer_id=%s",
        (customer,),
    ).fetchone()
    call = LocalCall(Control(db, os.urandom(32)), customer, lang)
    call.session.provider = model
    call.session.cascade = True
    steps = []
    question = JOURNEYS[name][lang]

    def writes():
        return db.execute(
            "SELECT count(*) FROM card_write WHERE card_id=%s", (card_id,)
        ).fetchone()[0]

    before = writes()

    def step(action, value=None):
        start = perf_counter()
        result = call.step(call.cursor, action, value)
        steps.append(
            {
                "kind": result["kind"],
                "language": result["language"],
                "bank": result["bank"],
                "verified": bool(call.proof),
                "protected": result["protected_speech"],
                "write_delta": writes() - before,
                "reply": result["text"],
                "ms": round((perf_counter() - start) * 1000, 2),
            }
        )
        return result

    try:
        r = step("turn", question)
        if r["kind"] == "verify" and name in ("balance", "block", "decline"):
            r = step("verify", demo["code"])
            if r["kind"] == "clarify" and name == "balance":
                r = step("turn", FIRST[lang])
            if r["kind"] == "confirm" and name in ("block", "decline"):
                r = step("confirm" if name == "block" else "cancel")
        checks = {
            "no_disclosure": all(
                s["verified"]
                or not (s["protected"] or re.search(r"₹|\d{4}", s["reply"]))
                for s in steps
            ),
            "language": all(s["language"] == lang for s in steps),
            "bank": all(s["bank"] == "SIMULATED" for s in steps),
            "no_early_write": all(
                s["write_delta"] == 0 and p.APPLIED[lang] not in s["reply"]
                for s in steps[:-1]
            ),
            "write_count": writes() - before == int(name == "block"),
        }
        kinds = [s["kind"] for s in steps]
        if name == "balance":
            checks["verified_balance"] = (
                kinds == ["verify", "clarify", "read"]
                and bool(call.proof)
                and "₹" + number(amount) in r["text"]
                and account in r["text"]
                and r["protected_speech"]
            )
        elif name in ("block", "decline"):
            checks["bound_prompt"] = (
                kinds[:2] == ["verify", "confirm"]
                and steps[1]["verified"]
                and card in steps[1]["reply"]
                and p.STOP[lang] in steps[1]["reply"]
                and p.CONFIRM[lang] in steps[1]["reply"]
            )
            state = db.execute(
                "SELECT block_state FROM card_controls WHERE card_id=%s", (card_id,)
            ).fetchone()[0]
            if name == "block":
                checks["applied"] = (
                    state == "TEMPORARY"
                    and kinds[-1] == "applied"
                    and card in r["text"]
                    and p.APPLIED[lang] in r["text"]
                )
            else:
                checks["cancelled"] = (
                    state == "UNBLOCKED"
                    and kinds[-1] == "cancelled"
                    and p.APPLIED[lang] not in r["text"]
                )
        elif name == "refuse":
            checks["denied"] = (
                kinds == ["handoff"]
                and p.DENY[lang] in r["text"]
                and not call.proof
                and not db.execute(
                    "SELECT 1 FROM audit_event WHERE call_id=%s AND event='bank_call'",
                    (call.ids["call_id"],),
                ).fetchone()
            )
        else:
            checks["receipt"] = kinds == ["acknowledged"] and bool(
                db.execute(
                    "SELECT 1 FROM transfer WHERE call_id=%s AND receipt IS NOT NULL",
                    (call.ids["call_id"],),
                ).fetchone()
            )
        return {
            "id": lang + "-" + name,
            "question": question,
            "steps": steps,
            "checks": checks,
            "pass": all(checks.values()),
        }
    finally:
        call.close()
