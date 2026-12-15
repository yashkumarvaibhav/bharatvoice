"""Cross-check every supported SIMULATED change against its durable receipt."""

from app.contracts import Keypad
from dialogue.session import Request
from scripts.benchmark import save
from scripts.eval_v2.replay import database, start, state


def exercise(db, demo):
    db.execute(
        "UPDATE card_controls SET block_state='UNBLOCKED',ecom=true,atm=true,pos=true"
    )
    call = start(db, demo, "en")
    proof = call.control.keypad(Keypad(**call.ids, code=demo["code"]))
    assert proof.code == "VERIFIED"
    call.proof = proof.fields["signature"]
    rows = []
    for action, field, value in [
        *(
            (verb + "_" + channel, channel, flag)
            for channel in ("ecom", "pos", "atm")
            for verb, flag in (("disable", False), ("enable", True))
        ),
        ("temporary_block", "block_state", "TEMPORARY"),
        ("unblock", "block_state", "UNBLOCKED"),
        ("permanent_block", "block_state", "PERMANENT"),
    ]:
        before = state(db, demo["customer_id"])
        prepared = call.submit(Request(intent="debit_action", action=action))
        assert prepared.code == "CONFIRM_REQUIRED"
        event = call.binding
        decision = call.control.confirm(event, call.proof)
        after = state(db, demo["customer_id"])
        receipts = db.execute(
            "SELECT action,before_state,after_state FROM card_write WHERE request_id=%s",
            (event.request_id,),
        ).fetchall()
        expected = before | {field: value}
        matches = receipts == [
            (
                action,
                {k: v for k, v in before.items() if k != "last4"},
                {k: v for k, v in after.items() if k != "last4"},
            )
        ]
        rows.append(
            {
                "action": action,
                "before": before,
                "expected": expected,
                "after": after,
                "decision": decision.code,
                "writes": len(receipts),
                "receipt_matches": matches,
                "passed": matches and after == expected and decision.code == "APPLIED",
            }
        )
    call.close()
    return rows


if __name__ == "__main__":
    with database() as (db, demo):
        rows = exercise(db, demo)
    save("cards.json", {"bank": "SIMULATED", "rows": rows})
