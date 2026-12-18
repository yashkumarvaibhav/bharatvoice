"""Trusted adapter for durable SIMULATED transfers."""

from dataclasses import replace
from uuid import UUID, uuid4

import psycopg

from app.languages import LANGUAGES, REGIONAL
from dialogue.answers import say
from dialogue.teams import TEAMS, canonical_team

ROUTES = {
    "ATM Disputes": ("Disputes", "ATM debit without cash"),
    **{name: (name, name + " assistance") for name in TEAMS},
    "Cards": ("Cards", "Card assistance"),
    "Card Disputes": ("Card Disputes", "Unrecognised card payment"),
    "Payment Disputes": ("Card Disputes", "Disputed payment"),
    "Fraud": ("Fraud", "Suspected fraud"),
    "Loans": ("Loans", "Loan assistance"),
    "Customer Support": ("General", "General assistance"),
    "Accounts": ("General", "Account enquiry"),
    "Deposits": ("General", "Deposit terms"),
    "Payments": ("General", "Payment enquiry"),
    "General": ("General", "General assistance"),
}
KINDS = {
    "read",
    "answer",
    "applied",
    "cancelled",
    "language",
    "clarify",
    "verify",
    "confirm",
    "pending",
    "handoff",
}


class Handoff:
    """Use observe on each serial Session reply. Only accept on explicit consent."""

    def __init__(self, control, call):
        self.control = control
        self.call = call
        self.db = control.conn
        self.offer = None
        self.summary = []

    @property
    def public_gap(self):
        return bool(self.offer and self.offer[3])

    def observe(self, reply):
        self.offer = None
        if reply.kind not in KINDS or reply.language not in LANGUAGES:
            raise ValueError("Unknown dialogue state")
        if reply.queue is not None and reply.queue not in ROUTES:
            raise ValueError("Unknown team")
        _, reason = ROUTES[reply.queue or "General"]
        team = canonical_team(reply.queue)
        self.summary = []
        if reply.kind == "pending":
            reason = "Card change unconfirmed"
        elif reply.reason:
            if reply.reason not in (
                "owner",
                "number",
                "secret",
                "override",
                "unknown",
                "Repeated confusion",
                "Human requested",
                "Service unavailable",
            ):
                raise ValueError("Unknown reason")
            reason = reply.reason
        elif not reply.queue:
            reason = {
                "clarify": "Clarification needed",
                "verify": "Verification needed",
                "confirm": "Confirmation needed",
            }.get(reply.kind, reply.kind)
        with self.control._serial(self.call):
            event = self.db.execute(
                """INSERT INTO audit_event(call_id,event,detail,language,reason)
                VALUES (%s,'dialogue',%s,%s,%s) RETURNING event_id""",
                (self.call, reply.kind, reply.language, reason),
            ).fetchone()[0]
            if reply.queue:
                self.control._audit(self.call, "transfer_offered", team)
        self.offer = (
            (event, team, reply.language, reply.public_gap) if reply.queue else None
        )
        if reply.queue and reply.queue != team:
            return replace(
                reply, text=team.join(reply.text.rsplit(reply.queue, 1)), queue=team
            )
        return reply

    def accept(self, *, available=True, lose_reply=False):
        """Return acknowledgement only after commit. Fault switches are local test inputs."""
        if (
            not self.db.closed
            and self.db.info.transaction_status != psycopg.pq.TransactionStatus.IDLE
        ):
            raise ValueError("Delivery requires independent commit")
        if not self.offer:
            raise ValueError("No active offer")
        event, team, lang, public_gap = self.offer
        try:
            receipt = self._deliver(event, team, available)
            if (
                isinstance(receipt, UUID)
                and not self.db.execute(
                    """SELECT 1 FROM transfer t JOIN audit_event e ON e.event_id=t.offer_id WHERE e.call_id=%s AND offer_id=%s
                AND team=%s AND receipt=%s""",
                    (self.call, event, team, receipt),
                ).fetchone()
            ):
                receipt = None
            if lose_reply:
                receipt = None
        except psycopg.Error:
            receipt = None
        if lang in REGIONAL:
            from dialogue.answers import Reply
            from dialogue.indic.phrases import ACK, RECEIPT

            received = isinstance(receipt, UUID)
            return Reply(
                lang,
                "acknowledged" if received else "receipt_pending",
                (ACK if received else RECEIPT)[lang].format(team=team),
                team,
            )
        if not isinstance(receipt, UUID):
            return say(
                lang,
                "receipt_pending",
                f"Receipt from {team} is pending. Would you like me to retry?",
                f"{team} से पुष्टि बाकी है। फिर कोशिश करूँ?",
                f"{team} ki receipt pending hai. Phir try karoon?",
            )
        if public_gap:
            return say(
                lang,
                "acknowledged",
                f"{team} received your question. You can ask another question while you wait.",
                f"{team} को आपका सवाल मिल गया है। इस बीच आप और सवाल पूछ सकते हैं।",
                f"{team} ko aapka sawaal mil gaya hai. Tab tak aap aur sawaal pooch sakte hain.",
            )
        return say(
            lang,
            "acknowledged",
            f"{team} received your request. The team will check your identity before helping. You can ask another question while you wait.",
            f"{team} को अनुरोध मिल गया है। टीम पहले आपकी पहचान जाँचेगी। इस बीच आप और सवाल पूछ सकते हैं।",
            f"{team} queue ko aapki request mil gayi hai. Team aapki pehchaan verify karegi. Tab tak aap aur sawaal pooch sakte hain.",
        )

    def _deliver(self, event, team, available):
        call = self.call
        with self.control._serial(call):
            latest = self.db.execute(
                """SELECT event_id FROM audit_event
                WHERE call_id=%s AND event='dialogue' ORDER BY event_id DESC LIMIT 1""",
                (call,),
            ).fetchone()
            if (
                latest != (event,)
                and not self.db.execute(
                    """SELECT 1 FROM transfer t JOIN audit_event e ON e.event_id=t.offer_id
                WHERE e.call_id=%s AND t.offer_id=%s AND t.team=%s AND t.receipt IS NULL""",
                    (call, event, team),
                ).fetchone()
            ):
                raise ValueError("Stale offer")
            # The legacy table has one primary key per call. Subsequent
            # tickets use their own key. offer_id links every ticket to
            # the original call for audit, verification and assignment.
            storage_key = (
                uuid4()
                if self.db.execute(
                    "SELECT 1 FROM transfer WHERE call_id=%s", (call,)
                ).fetchone()
                else call
            )
            created = self.db.execute(
                """INSERT INTO transfer(call_id,offer_id,ticket,team,summary,verified)
                SELECT %s,%s,%s,%s,%s,EXISTS(
                  SELECT 1 FROM verified_call JOIN keypad_credential USING(customer_id)
                  WHERE call_id=%s AND expires_at>clock_timestamp()
                  AND (locked_until IS NULL OR locked_until<=clock_timestamp()))
                ON CONFLICT(offer_id) DO NOTHING RETURNING ticket""",
                (storage_key, event, uuid4(), team, self.summary, call),
            ).fetchone()
            if created:
                self.control._consume(call, invalidate=True)
                self.control._audit(call, "transfer_requested", team, created[0])
        return deliver(self.control, call, offer_id=event, available=available)


def deliver(control, call, *, offer_id=None, available=True):
    """Retry from durable state on reconnect. Commit receipt before returning it."""
    if control.conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
        raise ValueError("Delivery requires independent commit")
    with control._serial(call):
        row = control.conn.execute(
            """SELECT t.ticket,t.receipt,t.team FROM transfer t
            JOIN audit_event e ON e.event_id=t.offer_id
            WHERE e.call_id=%s AND (%s::bigint IS NULL OR t.offer_id=%s)
            ORDER BY t.offer_id DESC LIMIT 1 FOR UPDATE OF t""",
            (call, offer_id, offer_id),
        ).fetchone()
        if not row:
            raise ValueError("No transfer")
        ticket, receipt, team = row
        if not receipt:
            control._audit(call, "delivery_attempt", team, ticket)
            if available:
                receipt = uuid4()
                control.conn.execute(
                    "UPDATE transfer SET receipt=%s WHERE ticket=%s", (receipt, ticket)
                )
                control._audit(call, "queue_acknowledged", team, receipt)
            else:
                control._audit(call, "error", "QUEUE_UNAVAILABLE", ticket)
    return receipt


def assign(conn, ticket, agent, *, release=False):
    with conn.transaction():
        row = conn.execute(
            """SELECT e.call_id,t.agent FROM transfer t JOIN audit_event e ON e.event_id=t.offer_id WHERE ticket=%s
            AND receipt IS NOT NULL FOR UPDATE""",
            (ticket,),
        ).fetchone()
        if not row:
            return False
        call, owner = row
        if owner == agent and not release:
            return True
        if owner != (agent if release else None):
            return False
        conn.execute(
            "UPDATE transfer SET agent=%s WHERE ticket=%s",
            (None if release else agent, ticket),
        )
        conn.execute(
            """INSERT INTO audit_event(call_id,event,request_id)
            VALUES (%s,%s,%s)""",
            (call, "released" if release else "assigned", ticket),
        )
    return True
