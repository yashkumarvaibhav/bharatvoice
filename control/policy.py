"""Only this service dispatches to the SIMULATED bank."""

from contextlib import contextmanager
from datetime import timedelta
from typing import Literal
from uuid import uuid4

import psycopg

from app.contracts import Confirmation, Decision, Keypad, Proposal, facts, result
from bank import caller, reads, records, writes
from control import verifier

CONFIRM_TTL = timedelta(seconds=60)
Fault = Literal["timeout_before", "timeout_after", "fail"]


def _valid_shape(p):
    if (p.intent == "debit_action") != (p.action is not None):
        return False
    intent, e = p.intent, p.entities
    allowed = set()
    if intent in (reads.SAVINGS | reads.HISTORY) - {"balances"}:
        allowed.update(("last4", "slot"))
    if intent in reads.CREDIT | reads.DEBIT or intent.startswith("fd_"):
        allowed.add("last4")
    if intent in reads.HISTORY | {"upcoming"}:
        allowed.update(("start", "end"))
    if intent == "card_labels":
        if not e.card_kind:
            return False
        allowed.update(("card_kind", "last4"))
    if intent == "switches":
        allowed.add("channels")
    if intent in {"large_transactions", "transactions"} and e.above is not None:
        allowed.add("single_account")
    if intent == "transactions":
        allowed.update(("above", "direction", "amount", "category", "latest", "count"))
        if e.count and (e.latest or (e.amount is not None and e.above is not None)):
            return False
    if intent in {"salary_credit", "salary_latest"}:
        allowed.add("amount")
    if intent == "large_transactions":
        allowed.update(("above", "direction"))
        if e.above is None:
            return False
    if intent in {
        "upcoming",
        "large_transactions",
        "salary_credit",
        "upi_total",
        "unclear_debit",
    } and not (e.start and e.end):
        return False
    if intent == "secondary_balance" and e.slot != 2:
        return False
    return e.model_dump(exclude_none=True).keys() <= allowed


class Control:
    def __init__(self, conn, key: bytes, *, fault: Fault | None = None):
        if not conn.autocommit or len(key) < 32:
            raise ValueError("autocommit connection and signing key required")
        self.conn = conn
        self.key = key
        self.fault = fault  # constructor-only simulation hook

    def _audit(self, call, event, detail=None, request=None, label=None):
        self.conn.execute(
            """INSERT INTO audit_event(call_id,event,detail,request_id,last4)
            VALUES (%s,%s,%s,%s,%s)""",
            (call, event, detail, request, label),
        )

    @contextmanager
    def _serial(self, call):
        with self.conn.transaction():
            self.conn.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (str(call),)
            )
            yield

    def _decision(self, call, outcome):
        self._audit(call, "policy_decision", outcome.code)
        return outcome

    def _consume(self, call, *, invalidate=False):
        row = self.conn.execute(
            """DELETE FROM pending_action WHERE call_id=%s
            RETURNING customer_id,request_id,action,last4,expires_at<=clock_timestamp(),revision""",
            (call,),
        ).fetchone()
        if row:
            _, request, action, label, expired, _ = row
            if expired or invalidate:
                self._audit(
                    call,
                    "confirmation_expired" if expired else "confirmation_invalidated",
                    action,
                    request,
                    label,
                )
        return row

    def deny_channel(self, call):
        with self._serial(call):
            self._audit(call, "error", "DENIED_CHANNEL")
            return self._decision(call, result("DENIED_CHANNEL"))

    def reject(self, call, source):
        with self._serial(call):
            if source == "proposal":
                self._audit(call, "proposal", "REDACTED")
                self._consume(call, invalidate=True)
            self._audit(call, "error", "INVALID_INPUT")
            return self._decision(call, result("DENIED_INPUT"))

    def issue_otp(self, call, customer, otp):
        with self._serial(call):
            last4 = caller.registered_ending(self.conn, customer)
            if not last4:
                return None
            code = otp.issue(call, customer)
            self._audit(call, "otp_issued")
            return {"type": "simulated_otp", "mobile_last4": last4, "code": code}

    def keypad(self, event: Keypad, *, otp=None) -> Decision:
        call = event.call_id
        with self._serial(call):
            self._audit(call, "verification_attempt")
            self._consume(call, invalidate=True)
            self.conn.execute("DELETE FROM verified_call WHERE call_id=%s", (call,))
            code, fields = verifier.verify(
                self.conn, self.key, call, event.customer_id, event.code, otp=otp
            )
            self._audit(call, "verification_result", code)
            return self._decision(call, result(code, **fields))

    def propose(self, p: Proposal, signature: str | None = None) -> Decision:
        call = p.call_id
        with self._serial(call):
            self._consume(call, invalidate=True)
            self._audit(call, "proposal", p.intent)
            if p.intent in {"cancel", "pause_block", "correction"} and _valid_shape(p):
                outcome = result("CANCELLED")
            elif not verifier.authenticated(
                self.conn, self.key, call, p.customer_id, signature
            ):
                outcome = result("DENIED_UNVERIFIED")
            elif p.intent in {"ReadFullPan", "BlockCard"}:
                outcome = result("DENIED_INTENT")
            elif not _valid_shape(p):
                outcome = result("DENIED_INPUT")
            elif p.intent in {"block", "retained_block"}:
                outcome = result("CLARIFY", reason="card_kind_and_duration")
            elif p.intent == "personal_gap":
                outcome = facts("unavailable")
            elif p.entities.last4 and p.intent.startswith("fd_"):
                outcome = facts("fd_identifier")
            elif p.entities.last4 and not self._owns_label(p):
                # Identical decision for foreign and absent labels.
                outcome = result("NOT_FOUND")
            elif p.intent == "account_choices":
                labels = self.conn.execute(
                    "SELECT last4 FROM savings_labels JOIN keypad_credential USING(cif) WHERE customer_id=%s ORDER BY slot",
                    (p.customer_id,),
                )
                outcome = result("CHOOSE_ACCOUNT", labels=[v for (v,) in labels])
            else:
                outcome = self._read(p)
            return self._decision(call, outcome)

    def _owns_label(self, p):
        # Only consult this verified principal's masked entitlement projection.
        source = (
            "debit_card"
            if p.intent in reads.DEBIT or p.entities.card_kind == "debit"
            else "customer"
            if p.intent in reads.CREDIT or p.entities.card_kind == "credit"
            else "savings_labels"
        )
        field = "cc_last4" if source == "customer" else "last4"
        return (
            self.conn.execute(
                f"SELECT 1 FROM keypad_credential JOIN {source} USING(cif) WHERE customer_id=%s AND {field}=%s",
                (p.customer_id, p.entities.last4),
            ).fetchone()
            is not None
        )

    def _read(self, p):
        call = p.call_id
        self._audit(call, "bank_call", p.intent)
        try:
            with self.conn.transaction():
                response = reads.read(self.conn, p.customer_id, p.intent, p.entities)
        except (psycopg.Error, TimeoutError):
            self._audit(call, "error", "READ_FAILED")
            response = result("FAILED")
        self._audit(call, "bank_result", response.code)
        if not p.action or response.code != "OK":
            return response
        label = response.fields["last4"]
        request = uuid4()
        expires = self.conn.execute(
            """INSERT INTO pending_action
            (call_id,customer_id,request_id,action,last4,expires_at,revision)
            SELECT %s,customer_id,%s,%s,last4,clock_timestamp()+%s,revision
            FROM card_controls JOIN debit_card USING(card_id)
            JOIN keypad_credential USING(cif) WHERE customer_id=%s AND last4=%s
            RETURNING expires_at""",
            (call, request, p.action, CONFIRM_TTL, p.customer_id, label),
        ).fetchone()[0]
        self._audit(call, "confirmation_issued", p.action, request, label)
        return result(
            "CONFIRM_REQUIRED",
            request_id=request,
            last4=label,
            action=p.action,
            expires_at=expires,
        )

    def confirm(self, event: Confirmation, signature: str | None = None) -> Decision:
        # An outer transaction would make a successful savepoint look like
        # a verified commit. The confirmation must own the transaction.
        if self.conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
            return result("PENDING")
        try:
            return self._confirm(event, signature)
        except psycopg.Error:
            # COMMIT may have lost its reply. Never retry the write.
            if not self.conn.closed:
                try:
                    return self._recover(event, "WRITE_ERROR")
                except psycopg.Error:
                    pass
            return result("PENDING", request_id=event.request_id)

    def _confirm(self, event, signature):
        call = event.call_id
        with self._serial(call):
            row = self._consume(call)
            if not verifier.authenticated(
                self.conn, self.key, call, event.customer_id, signature
            ):
                denial = "DENIED_UNVERIFIED"
            elif not row or row[:4] != (
                event.customer_id,
                event.request_id,
                event.action,
                event.last4,
            ):
                denial = "DENIED_CONFIRMATION"
            elif row[4]:
                denial = "EXPIRED_CONFIRMATION"
            else:
                denial = None
            if denial:
                self._audit(call, "confirmation_rejected", denial)
                return self._decision(call, result(denial))
            self._audit(
                call, "confirmation_used", event.action, event.request_id, event.last4
            )
            self._audit(call, "bank_call", event.action, event.request_id, event.last4)
            try:
                if self.fault == "timeout_before":
                    raise TimeoutError
                if self.fault == "fail":
                    raise RuntimeError
                # Keep consumption outside the savepoint. A mismatched
                # result or missing receipt must roll back the state change.
                with self.conn.transaction():
                    response = writes.apply(self.conn, event, expected_revision=row[5])
                    if not isinstance(response, Decision):
                        raise TypeError("missing write result")
                    if response.code == "APPLIED":
                        field, expected = writes.TARGETS[event.action]
                        if (
                            response.fields
                            != {
                                "last4": event.last4,
                                "action": event.action,
                                field: expected,
                            }
                            or writes.reconcile(self.conn, event).code != "RECORDED"
                        ):
                            raise RuntimeError("unverified write result")
            except (TimeoutError, RuntimeError, TypeError, psycopg.Error) as exc:
                failure = "TIMEOUT" if isinstance(exc, TimeoutError) else "WRITE_ERROR"
            else:
                if self.fault != "timeout_after":
                    self._audit(call, "bank_result", response.code, event.request_id)
                    return self._decision(call, response)
                failure = "TIMEOUT"
        # Commit the consumption and any write before simulating a lost reply.
        return self._recover(event, failure)

    def _recover(self, event, failure):
        call = event.call_id
        with self._serial(call):
            # A failed COMMIT also rolled back consumption. Invalidate only
            # this request, never a later replacement on the same call.
            self.conn.execute(
                "DELETE FROM pending_action WHERE call_id=%s AND request_id=%s",
                (call, event.request_id),
            )
            self._audit(call, "bank_result", failure, event.request_id)
            self._audit(call, "error", failure, event.request_id)
            self._audit(call, "bank_call", "RECONCILE", event.request_id)
            try:
                status = writes.reconcile(self.conn, event)
            except (TimeoutError, psycopg.Error):
                self._audit(call, "error", "RECONCILIATION_ERROR", event.request_id)
                status = result("UNKNOWN")
            self._audit(call, "bank_result", status.code, event.request_id, event.last4)
            return self._decision(
                call,
                result(
                    "FAILED" if status.code == "NOT_APPLIED" else "PENDING",
                    request_id=event.request_id,
                    reconciled=status.code == "RECORDED",
                    **status.fields,
                ),
            )


def lookup_key(mobile):
    return caller.lookup_key(mobile)


def identify(conn, key):
    return caller.match(conn, key)


def admin_records(conn, number):
    """Only for the separately authenticated read-only operator service."""
    if number is None:
        return records.directory(conn)
    return records.snapshot(conn, number)
