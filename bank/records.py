"""Masked, read-only SIMULATED bank projection for the operator."""

from psycopg.rows import dict_row

from bank.writes import TARGETS


def directory(conn):
    """Same stable workbook ordering as snapshot. No balances or bank keys."""
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        customers = cur.execute(
            """SELECT row_number() OVER (ORDER BY cif) AS number, customer_name AS name,
                      right(mobile,4) AS mobile_last4, right(cif,4) AS cif_last4
               FROM customer ORDER BY cif"""
        ).fetchall()
        return {"bank": "SIMULATED", "customers": customers}


def _products(row):
    # Dates are the original calendar dates, even if the source schedule
    # conflicts. Only receipt timestamps need a time zone conversion.
    return {
        "name": row["customer_name"],
        "mobile_last4": row["mobile_last4"],
        "cif_last4": row["cif"][-4:],
        "fd": None
        if row["fd_balance"] is None
        else {
            "balance": str(row["fd_balance"]),
            "rate_pct": str(row["fd_rate_pct"]),
            "maturity": row["fd_maturity"].isoformat(),
        },
        "loan": None
        if row["loan_balance"] is None
        else {
            "balance": str(row["loan_balance"]),
            "emi_amount": str(row["emi_amount"]),
            "paid": row["emis_paid"],
            "remaining": row["emis_left"],
            "due": row["emi_due"].isoformat(),
        },
        "credit": None
        if row["cc_last4"] is None
        else {
            "last4": row["cc_last4"],
            "type": row["cc_type"],
            "outstanding": str(row["cc_outstanding"]),
            "limit": str(row["cc_limit"]),
            "bill": row["cc_bill"].isoformat(),
            "due": row["cc_due"].isoformat(),
        },
    }


def snapshot(conn, number):
    with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        row = cur.execute(
            """SELECT cif, customer_name, right(mobile,4) AS mobile_last4,
                      fd_balance,fd_rate_pct,fd_maturity,
                      loan_balance,emi_amount,emis_paid,emis_left,emi_due,
                      cc_last4,cc_type,cc_outstanding,cc_limit,cc_bill,cc_due,
                      count(*) OVER () AS total,
                      transaction_timestamp() AT TIME ZONE 'Asia/Kolkata' AS checked
               FROM customer ORDER BY cif OFFSET %s LIMIT 1""",
            (number - 1,),
        ).fetchone()
        if not row:
            return None
        savings = cur.execute(
            """SELECT slot,last4,account_type AS type,balance::text AS balance
               FROM savings_labels WHERE cif=%s ORDER BY slot""",
            (row["cif"],),
        ).fetchall()
        # Join by the complete bank key before masking. Each source row is
        # independent, including repeated transactions on the same date.
        transactions = cur.execute(
            """SELECT s.slot, right(s.account_no,4) AS last4,
                      t.txn_date AS date,t.description,t.txn_type AS direction,
                      t.amount::text AS amount
               FROM savings s JOIN bank_transaction t USING(account_no)
               WHERE s.cif=%s ORDER BY t.txn_date DESC,t.source_row""",
            (row["cif"],),
        ).fetchall()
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
            "accounts": len(savings),
            "savings": savings,
            "transactions": transactions,
            **_products(row),
            "checked": row["checked"].isoformat(timespec="seconds"),
            "cards": cards,
            "changes": changes,
            "legacy": legacy,
        }
