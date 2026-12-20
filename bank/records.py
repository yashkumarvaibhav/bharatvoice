"""Masked, read-only SIMULATED bank projection for the operator."""

from psycopg.rows import dict_row

from bank.writes import TARGETS


def snapshot(conn, number):
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        row = cur.execute(
            """SELECT cif, total, (SELECT count(*) FROM savings s WHERE s.cif=c.cif) AS accounts,
                      transaction_timestamp() AT TIME ZONE 'Asia/Kolkata' AS checked
               FROM (SELECT cif, count(*) OVER () AS total FROM customer
                     ORDER BY cif OFFSET %s LIMIT 1) c""",
            (number - 1,),
        ).fetchone()
        if not row:
            return None
        cards = cur.execute(
            """SELECT last4,block_state,ecom,pos,atm FROM debit_card
               LEFT JOIN card_controls USING(card_id) WHERE cif=%s ORDER BY last4""",
            (row["cif"],),
        ).fetchall()
        if any(card["block_state"] is None for card in cards):
            raise ValueError("Missing controls")
        changes, legacy = [], []
        for receipt in cur.execute(
            """SELECT last4,action,durable,recorded_at AT TIME ZONE 'Asia/Kolkata' AS at,
                      before_state,after_state FROM card_write JOIN debit_card USING(card_id)
               WHERE cif=%s ORDER BY recorded_at DESC,request_id""",
            (row["cif"],),
        ):
            action = receipt["action"]
            field, _ = TARGETS[action]
            item = {
                "last4": receipt["last4"],
                "action": action,
                "at": receipt["at"].isoformat(timespec="seconds"),
            }
            if receipt["durable"]:
                changes.append(
                    item
                    | {
                        "before": receipt["before_state"][field],
                        "after": receipt["after_state"][field],
                    }
                )
            else:
                legacy.append(item)
        return {
            "bank": "SIMULATED",
            "number": number,
            "total": row["total"],
            "accounts": row["accounts"],
            "checked": row["checked"].isoformat(timespec="seconds"),
            "cards": cards,
            "changes": changes,
            "legacy": legacy,
        }
