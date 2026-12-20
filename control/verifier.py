"""SIMULATED keypad only. Neither digits nor signed credentials belong in events."""

import hashlib
import hmac
import json
import os
import secrets
import tempfile
from datetime import timedelta
from pathlib import Path
from time import monotonic
from uuid import uuid4

SESSION_TTL = timedelta(minutes=10)
OTP_SECONDS = 5 * 60
LOCKOUT = timedelta(minutes=15)
MAX_FAILURES = 3
DEMO_FILE = Path(".demo-codes.json")


def _digest(code, salt):
    return hashlib.scrypt(code.encode(), salt=salt, n=2**14, r=8, p=1)


class OneTimeCode:
    """One SIMULATED challenge per socket, accessed under the LocalCall lock."""

    def __init__(self):
        self.clear()

    def clear(self):
        self.binding = self.salt = self.digest = None
        self.deadline = 0

    def active(self):
        if monotonic() >= self.deadline:
            self.clear()
        return self.digest is not None

    def issue(self, call, customer):
        self.clear()
        code = f"{secrets.randbelow(10**6):06}"
        self.salt = secrets.token_bytes(16)
        self.digest = _digest(code, self.salt)
        self.binding = (call, str(customer))
        self.deadline = monotonic() + OTP_SECONDS
        return code

    def matches(self, call, customer, code):
        return (
            self.active()
            and self.binding == (call, str(customer))
            and hmac.compare_digest(_digest(code, self.salt), self.digest)
        )


def provision(cur, cifs, rotate=False, *, previous=DEMO_FILE):
    """SIMULATED operator export in workbook order. Never reset a lock on seed."""
    cur.execute("LOCK TABLE keypad_credential IN SHARE ROW EXCLUSIVE MODE")
    existing = {
        cif: (customer, salt, digest, issued)
        for cif, customer, salt, digest, issued in cur.execute(
            "SELECT cif,customer_id,salt,digest,issued FROM keypad_credential"
        )
    }
    if not rotate and all(cif in existing and existing[cif][3] for cif in cifs):
        return []

    # Pre-12d only the first five codes were issued. Verify the operator
    # copy against this database before retaining any of its entries.
    kept = {}
    if existing and not rotate:
        try:
            records = json.loads(previous.read_text())
            for row in records:
                code = row["code"]
                if not (len(code) == 8 and code.isascii() and code.isdigit()):
                    raise ValueError
                kept[row["customer_id"]] = code
            if len(set(kept.values())) != len(records):
                raise ValueError
            for i, cif in enumerate(cifs):
                if cif not in existing:
                    continue
                customer, salt, digest, issued = existing[cif]
                if (
                    i < 5 or issued or str(customer) in kept
                ) and not hmac.compare_digest(
                    _digest(kept[str(customer)], salt), digest
                ):
                    raise ValueError
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise ValueError(
                "SIMULATED upgrade requires the matching private operator file"
            ) from None

    used = set(kept.values())
    demo = []
    for cif in cifs:
        customer = existing[cif][0] if cif in existing else uuid4()
        code = kept.get(str(customer))
        if code:
            cur.execute(
                "UPDATE keypad_credential SET issued=true WHERE customer_id=%s",
                (customer,),
            )
        else:
            while True:
                code = f"{secrets.randbelow(10**8):08}"
                if code not in used:
                    break
            used.add(code)
            salt = secrets.token_bytes(16)
            cur.execute(
                """INSERT INTO keypad_credential(customer_id,cif,salt,digest,issued)
                   VALUES (%s,%s,%s,%s,true) ON CONFLICT(cif) DO UPDATE SET
                   salt=excluded.salt,digest=excluded.digest,issued=true""",
                (customer, cif, salt, _digest(code, salt)),
            )
            if cif in existing:
                cur.execute(
                    "DELETE FROM verified_call WHERE customer_id=%s", (customer,)
                )
        demo.append({"customer_id": str(customer), "code": code})
    return demo


def save_demo(demo, path=DEMO_FILE):
    if demo:
        with tempfile.NamedTemporaryFile(
            "w", dir=path.parent, prefix=".demo-codes-", delete=False
        ) as f:
            json.dump(demo, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, path)


def _sign(key, call, customer, nonce, expiry):
    payload = f"{call}|{customer}|{nonce}|{int(expiry.timestamp())}".encode()
    return hmac.digest(key, payload, "sha256").hex()


def verify(conn, key, call, customer, code, *, otp=None):
    row = conn.execute(
        """SELECT salt,digest,failures,locked_until,clock_timestamp()
        FROM keypad_credential WHERE customer_id=%s FOR UPDATE""",
        (customer,),
    ).fetchone()
    if not row:
        return "VERIFICATION_FAILED", {}
    salt, digest, failures, locked, now = row
    if locked and locked > now:
        if otp:
            otp.clear()
        return "LOCKED", {}
    raw = code.get_secret_value()
    valid = (
        otp is not None and otp.matches(call, customer, raw)
        if len(raw) == 6
        else hmac.compare_digest(_digest(raw, salt), digest)
    )
    if not valid:
        attempts = 1 if locked else failures + 1
        until = now + LOCKOUT if attempts >= MAX_FAILURES else None
        conn.execute(
            "UPDATE keypad_credential SET failures=%s,locked_until=%s WHERE customer_id=%s",
            (attempts, until, customer),
        )
        if until and otp:
            otp.clear()
        return ("LOCKED" if until else "VERIFICATION_FAILED"), {}
    if otp:
        otp.clear()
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
