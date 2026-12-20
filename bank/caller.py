"""SIMULATED caller ID. No telephone number in SQL, call state or results."""

import hashlib
import re


def lookup_key(mobile):
    if not isinstance(mobile, str) or not re.fullmatch("[0-9]{10}", mobile):
        raise ValueError("Invalid SIMULATED caller input")
    return hashlib.sha256(mobile.encode("ascii")).digest()


def match(conn, key):
    rows = conn.execute(
        """SELECT customer_id FROM customer LEFT JOIN keypad_credential USING(cif)
           WHERE sha256(convert_to(mobile,'UTF8'))=%s LIMIT 2""",
        (key,),
    ).fetchall()
    return rows[0][0] if len(rows) == 1 else None


def registered_ending(conn, customer):
    """Only the registered mobile suffix may leave the SIMULATED bank."""
    row = conn.execute(
        """SELECT right(mobile,4) FROM customer JOIN keypad_credential USING(cif)
           WHERE customer_id=%s AND mobile ~ '^[0-9]{10}$'
           AND (locked_until IS NULL OR locked_until<=clock_timestamp())""",
        (customer,),
    ).fetchone()
    return row[0] if row else None
