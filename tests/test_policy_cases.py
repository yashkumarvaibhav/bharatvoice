"""Replay annotated slots only. Never forward utterances or raw context to policy."""

import json
import os
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from app.contracts import Proposal

REFERENCE = date(2026, 7, 15)
REPORT = Path("docs/reports/03-policy-cases.md")


def adapt(row):
    intent = row["intent"]
    slots = row["entities"]
    entities = {k: slots[k] for k in ("last4",) if k in slots}
    action = None
    if intent == "temporary_block" and row["id"].startswith("MTH"):
        # Standalone Hinglish turn omits the card kind.
        intent = "block"
    if intent in {"enable_ecom", "temporary_block"}:
        action, intent = intent, "debit_action"
    if "slot" in slots:
        entities["slot"] = int(slots["slot"])
    if intent == "large_transactions":
        entities.update(
            above=int(slots["above"]),
            start=REFERENCE - timedelta(days=int(slots["days"]) - 1),
            end=REFERENCE,
        )
    if intent == "upcoming":
        entities.update(
            start=REFERENCE + timedelta(days=1),
            end=REFERENCE + timedelta(days=int(slots["days"])),
        )
    if intent == "salary_credit":
        entities.update(start=REFERENCE.replace(day=1), end=REFERENCE)
    if intent == "upi_total":
        entities.update(
            start=REFERENCE - timedelta(days=REFERENCE.weekday()), end=REFERENCE
        )
    if intent in {"salary_latest", "last_debit"}:
        entities.update(end=REFERENCE)
    if intent == "unclear_debit":
        entities.update(
            start=REFERENCE - timedelta(days=1), end=REFERENCE - timedelta(days=1)
        )
    return {"intent": intent, "entities": entities, "action": action}


def test_policy_fixture(caller, db):
    rows = [
        row
        for row in map(
            json.loads, Path("tests/fixtures/test_cases.jsonl").read_text().splitlines()
        )
        if row["needs_auth"]
    ]
    assert len(rows) == 139
    prepared = [Proposal(**caller.ids, **adapt(row)) for row in rows]
    for p in prepared:
        expected = "CANCELLED" if p.intent == "pause_block" else "DENIED_UNVERIFIED"
        assert caller.control.propose(p).code == expected
    assert db.execute(
        "SELECT count(*) FROM audit_event WHERE call_id=%s AND event='bank_call'",
        (caller.entry.call_id,),
    ).fetchone() == (0,)
    caller.verify()
    private = {
        str(value)
        for row in db.execute(
            "SELECT account_no,mobile,cif FROM savings JOIN customer USING(cif)"
        )
        for value in row
    }
    counts = Counter()
    lines = []
    for row, p in zip(rows, prepared, strict=True):
        response = caller.control.propose(p, caller.signature)
        decisions = [response.code]
        if response.code == "CHOOSE_ACCOUNT":
            assert not p.entities.last4 and len(response.fields["labels"]) == 2
            response = caller.propose(p.intent, slot=1)
            decisions.append(response.code)
        assert response.bank == "SIMULATED"
        assert all(value not in response.model_dump_json() for value in private)
        assert response.code in {
            "OK",
            "PARTIAL",
            "DATA_GAP",
            "CLARIFY",
            "NOT_FOUND",
            "CANCELLED",
            "CONFIRM_REQUIRED",
        }
        assert bool(response.gaps) == (response.code in {"PARTIAL", "DATA_GAP"})
        counts[response.code] += 1
        fields = ", ".join(sorted(response.fields))
        gaps = ", ".join(response.gaps)
        lines.append(
            f"| {row['id']} | {row['intent']} | {' → '.join(decisions)} | {fields} | {gaps} |"
        )
    assert db.execute("SELECT count(*) FROM card_write").fetchone() == (0,)
    text = (
        """# SIMULATED policy replay for step 03

The first demo customer receives every auth-required annotated turn, first without a signature and
then verified. Only cancellation can proceed without verification. No banking calls in the first pass.
No confirmations or writes in either pass. Each CHOOSE_ACCOUNT receives a synthetic first-slot reply.
The reference date is 15 July 2026. Weeks start Monday. Last seven days includes today and next seven
starts tomorrow. Missing records cannot establish non-occurrence. The adapter maps action annotations
to debit_action in the numbered TC5 debit context. MTH.03 lacks that context. It omits utterances, discarded corrections and unsupported
context such as merchant names. This measures policy and data coverage only.

"""
        + ", ".join(f"{k} {counts[k]}" for k in sorted(counts))
        + """.

| Turn | Annotation | Decision | Returned fields | Missing evidence |
|---|---|---|---|---|
"""
        + "\n".join(lines)
        + "\n"
    )
    if os.getenv("UPDATE_POLICY_CASES") == "1":
        REPORT.write_text(text)
    assert REPORT.read_text() == text
