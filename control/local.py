"""Serial, in-memory SIMULATED adapter. No raw text or keypad values in call state."""

import re
import unicodedata
from dataclasses import replace
from secrets import token_urlsafe
from threading import Lock
from uuid import uuid4

from app.calendar import as_of
from app.contracts import Confirmation, Keypad, Proposal, result
from app.languages import REGIONAL
from control import agenda, verifier
from control.conversation import Conversation
from control.queue import Handoff
from dialogue import accessibility
from dialogue.amounts import DIGITS
from dialogue.answers import Reply, say
from dialogue.indic.adapter import Regional
from dialogue.indic.render import localize
from dialogue.languages import (
    preference,
    spoken_language,
    spoken_ordinal,
    spoken_preference,
)
from dialogue.readback import Readback
from dialogue.refusals import refusal
from dialogue.rewrite import private_query, public_question
from dialogue.session import Session, redact

# The ASR can mix digit words, scripts and punctuation within a single code.
UNIT = r"(?:\d|" + "|".join(DIGITS) + r"|छः|char|che|chhah|sunya)"
DIGIT_RUN = re.compile(rf"(?<!\w){UNIT}(?:[\s,.-]*{UNIT}){{3,}}(?!\w)")
DECLINE = re.compile(r"(?:no|nope|nahi[n]?|नहीं|नही|मत)(?: thanks| thank you| ji| जी)?")
SPOKEN_DECLINE = re.compile(
    r"(?:(?:na|ना|जी नहीं|जी नही|नहीं|नही|nahin?)"
    r"(?: धन्यवाद| शुक्रिया| shukriya)?|"
    r"(?:no |please )?(?:don['’]?t|do not|never) (?:connect|transfer)(?: me)?|"
    r"(?:नहीं |nahi )?(?:transfer|ट्रांसफर|ट्रांसफ़र) (?:mat karo|मत करो|मत कीजिए))"
)
PERSON = re.compile(
    r"\b(?:agent|human|person|representative|specialist|executive|support team|insaan)\b"
    r"|प्रतिनिधि|इंसान|सहायता टीम"
)
NEGATIVE = re.compile(r"\b(?:no|not|never|don['’]?t|nahin?|mat)\b|नहीं|नही|मत ")


def declined(text):
    words = re.sub(r"[\s.,?!।…]+", " ", text).strip()
    return bool(
        DECLINE.fullmatch(words)
        or SPOKEN_DECLINE.fullmatch(words)
        or (
            NEGATIVE.search(words)
            and (
                PERSON.search(words)
                or re.search(r"\btransfer(?:red)?\b|ट्रांसफ़?र", words)
            )
        )
    )


def sensitive_speech(text):
    """Check mixed/spaced runs before number readback, after offered choices."""
    value = redact(text)
    if not value:
        return bool(text.strip())
    for match in DIGIT_RUN.finditer(value):
        # redact already checked longer runs and adjacent monetary labels.
        if re.fullmatch(r"\d{1,3}(?:,\d{2})*,\d{3}|\d{5,}", match[0]):
            continue
        if re.fullmatch(r"\d{4}", match[0]) and (
            re.search(
                r"(?:ending(?: in)?|last four|आखिरी|अंतिम चार|₹|rupees?|inr|rs\.?) *$",
                value[: match.start()],
            )
            or re.match(
                r" *(?:वाले (?:डेबिट कार्ड|खाते)|rupees?|रुपये?|lakh|crore)",
                value[match.end() :],
            )
        ):
            continue
        return True
    return False


class Stale(ValueError):
    """An event for another call, another turn or an unavailable control."""


class LocalCall:
    def __init__(self, control, customer, language, *, queue_offline_once=False):
        self.lock = Lock()
        self.control = control
        self.ids = {"call_id": uuid4(), "customer_id": customer}
        self.otp = verifier.OneTimeCode()
        self.handoff = Handoff(control, self.ids["call_id"])
        self.proof = self.binding = None
        self.session = Session(self.submit, language, today=as_of())
        self.slow = self.simple = False
        self.first_words = True
        self.regional = Regional()
        self.plan = Conversation(self.session)
        self.numbers = Readback()
        self.expired = False
        self.offline = queue_offline_once
        self.accepted = False
        self.queued_team = None
        self.pending_offer = None
        self.phase = "ready"
        self.cursor = token_urlsafe()

    def submit(self, request):
        self.binding = None
        if self.ids["customer_id"] is None:
            if request.intent in {"cancel", "correction", "pause_block"}:
                return result("CANCELLED")
            self.control._audit(self.ids["call_id"], "policy_decision", "PUBLIC_ONLY")
            return result("PUBLIC_ONLY")
        proposal = Proposal(**self.ids, **request.model_dump())
        decision = self.control.propose(proposal, self.proof)
        if decision.code == "DENIED_UNVERIFIED" and self.proof:
            self.expired = True
            self.proof = None
        if decision.code == "CONFIRM_REQUIRED":
            fields = decision.fields
            self.binding = Confirmation(
                **self.ids,
                request_id=fields["request_id"],
                action=fields["action"],
                last4=fields["last4"],
            )
            # The dialogue only needs the readback slots.
            return decision.model_copy(
                update={
                    "fields": {
                        "action": self.binding.action,
                        "last4": self.binding.last4,
                    }
                }
            )
        return decision

    def issue_otp(self, cursor):
        """Only the socket adapter requests delivery. A retry keeps the same code."""
        with self.lock:
            customer = self.ids["customer_id"]
            if (
                not customer
                or not self.cursor
                or self.cursor != cursor
                or self.phase != "verify"
                or self.otp.active()
            ):
                return None
            return self.control.issue_otp(self.ids["call_id"], customer, self.otp)

    def verify(self, digits):
        self.proof = None
        event = Keypad(**self.ids, code=digits)
        decision = (
            self.control.keypad(event, otp=self.otp)
            if self.otp.active()
            else self.control.keypad(event)
        )
        if decision.code == "VERIFIED":
            self.proof = decision.fields["signature"]
        return decision.code

    def verification_reply(self, status, words):
        if status == "VERIFIED" and self.proof:
            return self.plan.resume_verified(words)
        if status == "LOCKED":
            self.session.clear()
            self.plan.pending_reads.clear()
            self.plan.remaining.clear()
            return say(
                self.session.language,
                "handoff",
                "Verification locked.",
                "सत्यापन लॉक है।",
                "Verification locked hai.",
                "General",
            )
        return say(
            self.session.language,
            "verify",
            "Verification failed. Try the demo keypad again.",
            "सत्यापन विफल। डेमो कीपैड पर फिर कोशिश करें।",
            "Verification fail hua. Demo keypad par phir try kijiye.",
        )

    def confirm(self):
        event, self.binding = self.binding, None
        decision = self.control.confirm(event, self.proof)
        reply = self.session.outcome(decision)
        state = {"temporary_block": "TEMPORARY", "permanent_block": "PERMANENT"}.get(
            event.action
        )
        if (
            state
            and decision.code == "PENDING"
            and decision.fields
            == {
                "request_id": event.request_id,
                "last4": event.last4,
                "reconciled": True,
                "block_state": state,
            }
        ):
            return say(
                reply.language,
                "pending",
                "I rechecked. Your debit card is now blocked.",
                "मैंने फिर जाँच की। आपका डेबिट कार्ड अब ब्लॉक है।",
                "Maine dobara check kiya. Aapka debit card ab block ho gaya hai.",
                "Cards",
            )
        if decision.code == "FAILED" and decision.fields == {
            "request_id": event.request_id,
            "last4": event.last4,
            "block_state": "UNBLOCKED",
            "reconciled": False,
        }:
            return say(
                reply.language,
                "handoff",
                "Your debit card was not blocked.",
                "आपका डेबिट कार्ड ब्लॉक नहीं हुआ।",
                "Aapka debit card block nahi hua.",
                "Cards",
            )
        return reply

    def select_language(self, text):
        s = self.session
        s.language, explicit = preference(
            text, s.language, s.detected, self.first_words
        )
        s.detected = None
        if text.strip():
            self.first_words = False
        return explicit

    def preference_reply(self, text):
        if self.phase in {"verify", "confirm", "acknowledged", "receipt_pending"}:
            return None
        if change := accessibility.match(text, accessibility.SLOW):
            table = accessibility.SLOW
            slow, simple = change[1], self.simple
        elif change := accessibility.match(text, accessibility.SIMPLE):
            table = accessibility.SIMPLE
            slow, simple = self.slow, change[1]
        else:
            return None
        cue, enabled = change
        self.control._audit(
            self.ids["call_id"],
            "accessibility",
            f"slow={int(slow)} simple={int(simple)}",
        )
        self.slow, self.simple = slow, simple
        s = self.session
        if self.first_words and s.language == "en" and cue != "en":
            s.language = cue
        self.first_words = False
        s.detected = None
        self.regional.language = s.language if s.language in REGIONAL else None
        message = table[s.language][2 if enabled else 3]
        # Keep outstanding selections and clarification context intact.
        phase = self.phase
        view = self.view(Reply(s.language, "language", message), include_plan=False)
        self.phase = phase
        return view

    def choice_input(self, text):
        """Never send an unoffered digit sequence to numeric readback."""
        if selected := self.offered_choice(text):
            return selected
        value = text.casefold().strip(" .!?।")
        if re.fullmatch(
            r"(?:(?:ending(?: in)?|last four|आखिरी|अंतिम चार) +)?(?:\d[ ,.-]*){4,}",
            value,
        ):
            return "[redacted]"
        return text

    def offered_choice(self, text):
        """Only an entire offered suffix may bypass generic number suppression.
        Translate locally to an ordinal, never forward the digits to a writer.
        """
        labels = self.session.labels
        if not labels or self.phase != "clarify" or not self.proof:
            return None
        value = unicodedata.normalize("NFKC", text).casefold().strip(" .!?।")
        value = re.sub(r"^(?:ending(?: in)?|last four|आखिरी|अंतिम चार) +", "", value)
        parts = re.split(r"[ ,.-]+", value)
        if len(parts) == 1 and re.fullmatch(r"\d{4}", value):
            parts = list(value)
        if len(parts) != 4:
            return None
        units = DIGITS | {"छः": "6", "char": "4"}
        digits = "".join(
            str(unicodedata.decimal(w))
            if len(w) == 1 and w.isdecimal()
            else units.get(w, "?")
            for w in parts
        )
        if digits not in labels or len(labels) > 3:
            return None
        return ("first", "second", "third")[labels.index(digits)]

    def step(self, cursor, action, value=None, *, words=None):
        with self.lock, accessibility.writing(self.simple):
            if not cursor or cursor != self.cursor:
                raise Stale
            if action == "verify":
                # Even the regional dialogue adapter sees only the outcome.
                value = self.verify(value) if self.phase == "verify" else None
            if action == "turn":
                value = self.choice_input(value)
            if action == "turn" and (reply := self.preference_reply(value)):
                return reply
            explicit = action == "turn" and self.select_language(value)
            if self.session.language in REGIONAL:
                return self.regional.step(
                    self, cursor, action, value, words, explicit=explicit
                )
            self.regional.language = None
            return self._step(cursor, action, value, words=words)

    def speech(self, cursor, text, confidence=None):
        with self.lock, accessibility.writing(self.simple):
            if (
                not self.cursor
                or cursor != self.cursor
                or self.phase in {"verify", "confirm"}
            ):
                raise Stale
            self.plan.require_consent = True
            text = self.choice_input(text)
            if (
                self.phase == "clarify"
                and self.proof
                and self.session.labels
                and self.session.active
                and not self.session.active.action
                and (ordinal := spoken_ordinal(text))
            ):
                text = ordinal
            if sensitive_speech(text):
                text = "[redacted]"
            if reply := self.preference_reply(text):
                return reply
            if self.session.language not in REGIONAL and (
                language := spoken_preference(text)
            ):
                self.first_words = False
                self.session.detected = None
                self.session.language = language
                reply = self.session.say(
                    "language",
                    "Let's continue in English.",
                    "हिंदी में बात करते हैं।",
                    "Hinglish mein baat karte hain.",
                )
                # Preserve an outstanding choice or read context, but a language
                # acknowledgement is never an invitation to accept an old offer.
                phase = self.phase
                view = self.view(self.observe(reply), include_plan=False)
                if phase in {"clarify", "read"}:
                    self.phase = phase
                return view
            explicit = self.select_language(text)
            if self.session.language in REGIONAL:
                return self.regional.step(
                    self,
                    cursor,
                    "turn",
                    text,
                    None,
                    speech=True,
                    confidence=confidence,
                    explicit=explicit,
                )
            self.regional.language = None
            if text == "[redacted]" and not self.session.uncertain:
                self.numbers.pending = None
                self.plan.reset()
                self.plan.state.held.clear()
                # Never plan the discarded turn. Retain only an outstanding
                # verified read choice, never a proposed change or a readback.
                s = self.session
                if not (self.proof and s.labels and s.active and not s.active.action):
                    s.clear()
                s.last_result = s.parsed = None
                warning = s.finish(refusal(s.language, "secret", "Customer Support"))
                return self.view(self.observe(warning))
            self.session.language = spoken_language(text, self.session.language)
            value, clarification = self.numbers.hear(
                text, self.session.language, confidence
            )
            if clarification:
                self.plan.reset()
                return self._step(cursor, "readback", clarification)
            return self._step(cursor, "turn", value)

    def accepts_offer(self, text):
        return bool(
            (self.handoff.offer or self.plan.choices)
            and re.fullmatch(
                r"(?:yes|please do|sure|ok(?:ay)?|haan?|han|हाँ|हां|जी हाँ|जी हां)(?: please| ji| जी)?",
                redact(text).strip(" .,!?।"),
            )
        )

    def _step(self, cursor, action, value, *, words=None):
        if self.session is not None and self.plan.session is not self.session:
            require_consent = self.plan.require_consent
            self.plan = Conversation(self.session)
            self.plan.require_consent = require_consent
        if not self.cursor or cursor != self.cursor:
            raise Stale
        if action in ("turn", "readback") and self.phase in (
            "acknowledged",
            "receipt_pending",
        ):
            if (
                self.phase == "receipt_pending"
                and not self.control.conn.execute(
                    "SELECT 1 FROM transfer WHERE offer_id=%s", (self.handoff.offer[0],)
                ).fetchone()
            ):
                # A mismatched or uncommitted result is not a queued request.
                raise Stale
            self.handoff.offer = None
            self.session.clear()
            self.binding = None
            self.plan.reset()
            self.phase = "ready"
        if self.phase in ("acknowledged", "receipt_pending") and action != "retry":
            if action in {"verify", "confirm", "cancel"}:
                notice = self.session.say(
                    self.phase,
                    "No keypad action is available after transfer was requested.",
                    "ट्रांसफ़र के अनुरोध के बाद कीपैड उपलब्ध नहीं है।",
                    "Transfer request ke baad keypad available nahi hai.",
                )
                return self.view(notice, include_plan=False)
            raise Stale
        if (
            action == "turn"
            and not self.session.return_offered
            and self.phase not in {"confirm", "verify"}
            and (
                self.handoff.offer
                or self.plan.choices
                or self.plan.require_consent
                and PERSON.search(redact(value))
            )
        ):
            answer = redact(value).strip(" .,!?।")
            if self.accepts_offer(answer):
                if self.plan.choices:
                    return self.view(self.plan.choice([], {}))
                action = "accept"
            elif declined(answer):
                for item in self.plan.unresolved:
                    item.outcome = "failed"
                    item.failure = "declined"
                self.plan.choices.clear()
                reply = self.session.say(
                    "clarify",
                    "Okay. How else can I help?",
                    "ठीक है। और क्या मदद कर सकती हूँ?",
                    "Theek hai. Aur kya help kar sakti hoon?",
                )
                response = self.view(self.observe(reply))
                self.plan.reset()
                self.plan.state.held.clear()
                return response
        if action == "retry" and self.phase == "answer" and self.pending_offer:
            self.handoff.offer = self.pending_offer
            reply = self.handoff.accept()
            if reply.kind == "acknowledged":
                self.queued_team = self.pending_offer[1]
                self.pending_offer = None
            return self.view(reply, include_plan=False)
        if action in ("accept", "retry"):
            if (
                not self.handoff.offer
                or self.phase == "acknowledged"
                or (action == "retry") != (self.phase == "receipt_pending")
            ):
                raise Stale
            self.accepted = True
            reply = self.handoff.accept(available=not self.offline)
            self.offline = False
            if self.handoff.summary and not self.handoff.public_gap:
                reply = replace(
                    reply, text=", ".join(self.handoff.summary) + ". " + reply.text
                )
        else:
            if action == "readback" and getattr(value, "kind", None) in (
                "clarify",
                "language",
            ):
                from dialogue.questions import Question

                self.plan.items = [
                    Question(1, "", False, "numeric clarification", "clarify")
                ]
                reply = value
            elif action == "turn":
                self.numbers.pending = None
                q = redact(value)
                balance_target = (
                    self.plan.balance_target(q)
                    if self.phase == "read" and self.proof
                    else None
                )
                if (
                    self.session.last_result
                    or self.session.labels
                    or self.proof
                    and (self.plan.account_label or self.plan.slot)
                ) and not verifier.authenticated(
                    self.control.conn,
                    self.control.key,
                    self.ids["call_id"],
                    self.ids["customer_id"],
                    self.proof,
                ):
                    self.session.last_result = None
                    self.proof = None
                    self.plan.slot = self.plan.account_label = None
                    if self.plan.holding == "saving":
                        self.plan.holding = self.plan.last_read = ""
                        if self.phase == "read":
                            self.session.active = None
                    if self.session.labels or balance_target == "other":
                        self.session.clear()
                        self.plan.reset()
                        return self.view(
                            self.session.say(
                                "clarify",
                                "Verification expired. Please repeat your request.",
                                "सत्यापन समाप्त हो गया। कृपया अपना सवाल दोहराएँ।",
                                "Verification expire ho gaya. Apna sawaal repeat kijiye.",
                            )
                        )
                    self.expired = True
                # The microphone is paused in these phases. A replacement
                # public text turn must void the old cursor and binding first.
                if (
                    self.phase in {"verify", "confirm"}
                    and public_question(q, None)
                    and not private_query(q)
                ):
                    stopped = self.session.cancel()
                    reply = stopped
                    if stopped.kind == "cancelled":
                        new = self.plan.start(value)
                        reply = replace(new, text=stopped.text + " " + new.text)
                elif self.plan.choices and q and not self.session.pending:
                    reply = self.plan.choose(value)
                elif (
                    self.phase == "clarify"
                    and self.plan.remaining
                    and self.plan.current
                ):
                    reply = self.plan.advance(self.session.turn(value))
                else:
                    if self.queued_team:
                        # Publish only the final response with the queue notice.
                        from voice.early import current_claim

                        token = current_claim.set(None)
                        try:
                            reply = self.plan.start(
                                value,
                                balance_target=balance_target,
                            )
                        finally:
                            current_claim.reset(token)
                    else:
                        reply = self.plan.start(value, balance_target=balance_target)
            elif action == "verify" and self.phase == "verify":
                reply = self.verification_reply(value, words)
            elif action == "confirm" and self.phase == "confirm" and self.binding:
                reply = self.confirm()
                self.session.last_result = reply
                if self.plan.current:
                    reply = self.plan.advance(reply)
            elif action == "cancel" and self.phase in ("verify", "confirm"):
                reply = self.session.cancel()
                for item in self.plan.items:
                    if item.outcome in {"confirm", "verify"}:
                        item.outcome = "cancelled"
                self.plan.remaining.clear()
                self.plan.pending_reads.clear()
            elif action in {"verify", "confirm", "cancel"}:
                # This cursor is current, but the requested control is unavailable.
                # Never read its value, create a binding, replay personal data or
                # advance the plan. Old cursors still fail before dispatch.
                if self.phase == "verify":
                    reply = self.session.say(
                        "verify",
                        "Please verify on the keypad first.",
                        "पहले कीपैड पर सत्यापन करें।",
                        "Pehle keypad par verify kijiye.",
                    )
                elif self.phase == "confirm" and self.binding:
                    reply = self.session.say(
                        "confirm",
                        "Review the pending change and confirm or cancel.",
                        "लंबित बदलाव की जाँच करके पुष्टि करें या रद्द करें।",
                        "Pending change check karke confirm ya cancel kijiye.",
                    )
                else:
                    reply = self.session.say(
                        "clarify",
                        "No keypad step is pending. Please tell me what you need.",
                        "अभी कीपैड की ज़रूरत नहीं है। क्या मदद चाहिए?",
                        "Abhi keypad ki zaroorat nahi hai. Kya madad chahiye?",
                    )
                return self.view(reply, include_plan=False)
            else:
                raise Stale
            if reply.kind == "verify" and self.expired:
                notice = {
                    "en": "Your verification session expired.",
                    "hi": "आपके सत्यापन की अवधि समाप्त हो गई है।",
                    "hinglish": "Aapka verification session expire ho gaya hai.",
                }
                reply = replace(reply, text=notice[reply.language] + " " + reply.text)
                self.expired = False
            if self.session.product_model and reply.citations:
                from dialogue.answers import DIGEST

                self.control._audit(self.ids["call_id"], "kb_version", DIGEST)
            reply = self.observe(reply)
            self.handoff.summary = self.plan.summary()
            if self.plan.direct and reply.queue:
                self.accepted = True
                ack = self.handoff.accept(available=not self.offline)
                self.offline = False
                reply = replace(
                    ack,
                    text=(reply.text + " " + ack.text).strip(),
                    citations=reply.citations,
                )
                self.plan.direct = False
            if reply.kind == "acknowledged":
                for item in self.plan.unresolved:
                    item.outcome = "transfer"
        if action in ("accept", "retry") and reply.kind == "acknowledged":
            for item in self.plan.unresolved:
                item.outcome = "transfer"
        if reply.kind == "receipt_pending":
            self.pending_offer = self.handoff.offer
        if reply.kind == "acknowledged":
            if self.pending_offer == self.handoff.offer:
                self.pending_offer = None
            self.queued_team = self.handoff.offer[1]
        elif self.queued_team and reply.kind == "answer" and reply.citations:
            team = self.queued_team
            notice = self.session.say(
                "answer",
                f"Your request is with {team}. Meanwhile,",
                f"आपका अनुरोध {team} के पास है। इस बीच,",
                f"Aapki request {team} ke paas hai. Tab tak,",
            )
            reply = replace(reply, text=notice.text + " " + reply.text)
        return self.view(reply)

    def regional_reply(self, reply):
        from dialogue.table_speech import render_table

        language = self.regional.language
        if not language:
            return reply
        protected = any(i.private and i.state == "answered" for i in self.plan.items)
        return localize(
            render_table(reply),
            language,
            self.session,
            self.regional.pending,
            protected,
        )

    def observe(self, reply):
        return self.handoff.observe(self.regional_reply(reply))

    def view(self, reply, *, include_plan=True, unavailable=None):
        from dialogue.table_speech import render_table

        if self.regional.language:
            if reply.language != self.regional.language or reply.kind in (
                "acknowledged",
                "receipt_pending",
            ):
                reply = self.regional_reply(reply)
        else:
            reply = render_table(reply)
        events = (
            self.plan.events(reply.kind)
            if include_plan and self.plan.items
            else []
            if unavailable is None and not include_plan
            else agenda.unavailable(
                unavailable,
                "call_closed"
                if reply.kind == "acknowledged"
                else "control_unavailable",
            )
        )
        for item in events:
            self.control._audit(
                self.ids["call_id"],
                "question_outcome",
                f"{item['number']} {item['topic']} {item['state']} {item.get('reason', '')}".rstrip(),
            )
        if reply.kind != "verify":
            self.otp.clear()
        self.phase = reply.kind
        self.cursor = token_urlsafe()
        sources = [
            {k: p[k] for k in ("id", "source", "section", "page", "effective_date")}
            for p in reply.citations
        ]
        return {
            "bank": reply.bank,
            "protected_speech": reply.kind in {"read", "confirm", "applied"}
            or bool(
                reply.kind in {"clarify", "cancelled"}
                and self.proof
                and (
                    self.session.labels
                    or self.session.active
                    and self.session.active.intent == "card_labels"
                )
            )
            or any(i.private and i.state == "answered" for i in self.plan.items),
            "outcomes": events,
            "summary": self.plan.summary() if include_plan else [],
            "cursor": self.cursor,
            "kind": reply.kind,
            "text": reply.text,
            "language": reply.language,
            "queue": reply.queue,
            "team": self.handoff.offer[1] if self.handoff.offer else None,
            "sources": sources,
            "label": self.binding.last4 if reply.kind == "confirm" else None,
            "ref": self.handoff.offer[0] if self.handoff.offer else None,
        }

    def close(self):
        with self.lock:
            if self.cursor:
                self._close()

    def _close(self):
        self.otp.clear()
        self.cursor = self.binding = self.proof = self.session = self.plan = (
            self.numbers
        ) = None
        call = self.ids["call_id"]
        with self.control._serial(call):
            self.control._consume(call, invalidate=True)
            self.control.conn.execute(
                "DELETE FROM verified_call WHERE call_id=%s", (call,)
            )
            self.control._audit(call, "call_ended")
