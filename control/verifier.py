"""SIMULATED keypad only. Neither digits nor signed credentials belong in events."""

import hashlib
import hmac
import json
import os
import secrets
import tempfile
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

SESSION_TTL = timedelta(minutes=10)
LOCKOUT = timedelta(minutes=15)
MAX_FAILURES = 3
DEMO_FILE = Path(".demo-codes.json")


def _digest(code, salt):
    return hashlib.scrypt(code.encode(), salt=salt, n=2**14, r=8, p=1)


def provision(cur, cifs, rotate=False):
    """Called within seed transaction. Discard plaintext outside the five demo rows."""
    existing = dict(cur.execute("SELECT cif,customer_id FROM keypad_credential"))
    demo = []
    for index, cif in enumerate(cifs):
        if cif in existing and not (rotate and index < 5):
            continue
        customer = existing.get(cif, uuid4())
        salt = secrets.token_bytes(16)
        code = f"{secrets.randbelow(10**8):08}"
        cur.execute(
            """INSERT INTO keypad_credential(customer_id,cif,salt,digest)
               VALUES (%s,%s,%s,%s) ON CONFLICT(cif) DO UPDATE SET
               salt=excluded.salt,digest=excluded.digest,failures=0,locked_until=NULL""",
            (customer, cif, salt, _digest(code, salt)),
        )
        if index < 5:
            cur.execute("DELETE FROM verified_call WHERE customer_id=%s", (customer,))
            demo.append({"customer_id": str(customer), "code": code})
    return demo


def save_demo(demo, path=DEMO_FILE):
    if len(demo) == 5:
        with tempfile.NamedTemporaryFile(
            "w", dir=path.parent, prefix=".demo-codes-", delete=False
        ) as f:
            json.dump(demo, f, indent=2)
        os.replace(f.name, path)


def _sign(key, call, customer, nonce, expiry):
    payload = f"{call}|{customer}|{nonce}|{int(expiry.timestamp())}".encode()
    return hmac.digest(key, payload, "sha256").hex()


def verify(conn, key, call, customer, code):
    row = conn.execute(
        """SELECT salt,digest,failures,locked_until,clock_timestamp()
        FROM keypad_credential WHERE customer_id=%s FOR UPDATE""",
        (customer,),
    ).fetchone()
    if not row:
        return "VERIFICATION_FAILED", {}
    salt, digest, failures, locked, now = row
    if locked and locked > now:
        return "LOCKED", {}
    if not hmac.compare_digest(_digest(code.get_secret_value(), salt), digest):
        attempts = 1 if locked else failures + 1
        until = now + LOCKOUT if attempts >= MAX_FAILURES else None
        conn.execute(
            "UPDATE keypad_credential SET failures=%s,locked_until=%s WHERE customer_id=%s",
            (attempts, until, customer),
        )
        return ("LOCKED" if until else "VERIFICATION_FAILED"), {}
    conn.execute(
        "UPDATE keypad_credential SET failures=0,locked_until=NULL WHERE customer_id=%s",
        (customer,),
    )
    nonce, expiry = uuid4(), now + SESSION_TTL
    conn.execute(
        "INSERT INTO verified_call VALUES (%s,%s,%s,%s)",
        (call, customer, nonce, expiry),
    )
    return "VERIFIED", {
        "signature": _sign(key, call, customer, nonce, expiry),
        "expires_at": expiry,
    }


def authenticated(conn, key, call, customer, signature):
    if not signature:
        return False
    row = conn.execute(
        """SELECT nonce,expires_at FROM verified_call JOIN keypad_credential USING(customer_id)
        WHERE call_id=%s AND customer_id=%s AND expires_at>clock_timestamp()
        AND (locked_until IS NULL OR locked_until<=clock_timestamp())""",
        (call, customer),
    ).fetchone()
    return bool(
        row
        and hmac.compare_digest(
            _sign(key, call, customer, *row).encode(), signature.encode()
        )
    )
