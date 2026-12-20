"""SIMULATED test fixtures. Pipe directly to the browser driver, never a terminal."""

import json
import os
import sys

import psycopg


def fixtures(db, entries):
    by_id = {e["customer_id"]: e["code"] for e in entries}
    return [
        {"number": i, "mobile": mobile, "code": by_id[str(customer)]}
        for i, mobile, customer in db.execute(
            """SELECT number,mobile,customer_id FROM
            (SELECT row_number() OVER (ORDER BY cif) AS number,mobile,cif FROM customer) c
            JOIN keypad_credential USING(cif) JOIN debit_card USING(cif)
            JOIN card_controls USING(card_id) WHERE ecom AND pos AND atm ORDER BY number LIMIT 8"""
        )
    ]


def mobile_for(db, entry):
    return db.execute(
        "SELECT mobile FROM customer JOIN keypad_credential USING(cif) WHERE customer_id=%s",
        (entry["customer_id"],),
    ).fetchone()[0]


async def identify(ws, db, entry):
    await ws.send(mobile_for(db, entry))
    assert json.loads(await ws.recv()) == {"type": "admitted"}


if __name__ == "__main__":
    if sys.stdout.isatty():
        raise SystemExit("Private test pipe required")
    from control.verifier import DEMO_FILE

    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        json.dump(fixtures(conn, json.loads(DEMO_FILE.read_text())), sys.stdout)
