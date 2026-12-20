"""SIMULATED debit writes. The request ID also identifies the durable receipt."""

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.contracts import result

TARGETS = {
    "temporary_block": ("block_state", "TEMPORARY"),
    "permanent_block": ("block_state", "PERMANENT"),
    "unblock": ("block_state", "UNBLOCKED"),
    **{
        f"{verb}_{channel}": (channel, enabled)
        for channel in ("ecom", "pos", "atm")
        for verb, enabled in (("enable", True), ("disable", False))
    },
}


def _owned(cur, event):
    return cur.execute(
        """SELECT card_id,revision,block_state,ecom,pos,atm FROM card_controls
        JOIN debit_card USING(card_id) JOIN keypad_credential USING(cif)
        WHERE customer_id=%s AND last4=%s FOR UPDATE OF card_controls""",
        (event.customer_id, event.last4),
    ).fetchone()


def apply(conn, event, *, expected_revision=None):
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        row = _owned(cur, event)
        if not row:
            return result("NOT_FOUND")
        card_id = row.pop("card_id")
        revision = row.pop("revision")
        prior = cur.execute(
            "SELECT card_id,action FROM card_write WHERE request_id=%s",
            (event.request_id,),
        ).fetchone()
        if prior:
            if prior == {"card_id": card_id, "action": event.action}:
                return result("DUPLICATE")
            return result("DENIED_CONFIRMATION")
        if expected_revision is None or revision != expected_revision:
            return result("DENIED_CONFIRMATION")
        key, value = TARGETS[event.action]
        if row["block_state"] == "PERMANENT":
            return result("PERMANENT_BLOCK")
        if event.action == "unblock" and row["block_state"] != "TEMPORARY":
            return result("NOT_TEMPORARY")
        if row[key] == value:
            return result("UNCHANGED")
        after = cur.execute(
            f"""UPDATE card_controls SET {key}=%s,revision=revision+1 WHERE card_id=%s
            RETURNING block_state,ecom,pos,atm""",
            (value, card_id),
        ).fetchone()
        if after != {**row, key: value}:
            raise RuntimeError("unverified state")
        cur.execute(
            """INSERT INTO card_write(request_id,card_id,action,before_state,after_state,durable)
            VALUES (%s,%s,%s,%s,%s,true)""",
            (event.request_id, card_id, event.action, Jsonb(row), Jsonb(after)),
        )
        return result("APPLIED", last4=event.last4, action=event.action, **{key: value})


def reconcile(conn, event):
    """Read receipt AND current state. Never infer application from matching state alone."""
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        row = _owned(cur, event)
        if not row:
            return result("UNKNOWN")
        receipt = cur.execute(
            """SELECT card_id,action,after_state FROM card_write
            WHERE request_id=%s AND durable""",
            (event.request_id,),
        ).fetchone()
        key, value = TARGETS[event.action]
        status = "UNKNOWN"
        if not receipt:
            status = "NOT_APPLIED"
        elif (
            receipt["card_id"] == row["card_id"]
            and receipt["action"] == event.action
            and receipt["after_state"][key] == row[key] == value
        ):
            status = "RECORDED"
        return result(status, last4=event.last4, **{key: row[key]})
