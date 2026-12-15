"""Per-call SIMULATED request plan. The bank remains reachable only via Session.submit."""

import re
from dataclasses import replace

from dialogue.actions import channel_change
from dialogue.answers import Reply
from dialogue.holdings import intent
from dialogue.questions import (
    ACTION,
    PRIVATE,
    URGENT,
    Question,
    outcomes,
    split,
    status,
    subject,
    topic,
)
from dialogue.refusals import forbidden
from dialogue.rewrite import product_terms
from dialogue.session import Request, redact
from dialogue.teams import canonical_team, team


class Conversation:
    def __init__(self, session):
        self.session = session
        self.holding = self.public_subject = ""
        self.slot = None
        self.planned = False
        self.items = []
        self.current = None
        self.remaining = []
        self.pending_reads = []
        self.clarifications = []
        self.unresolved = []
        self.choices = []
        self.direct = False

    def reset(self):
        self.items = []
        self.remaining = []
        self.pending_reads = []
        self.clarifications = []
        self.unresolved = []
        self.current = None
        self.direct = False
        self.choices = []

    def start(self, text):
        self.reset()
        s = self.session
        q = redact(text)
        self.planned = False
        if s.product_model:
            from dialogue.cache_writer import public_only
            from dialogue.generation import READ_FIELDS, Part, propose

            # Keep pending state, safety gates, single deterministic reads and
            # actions on the trusted session path. Never split an action by model.
            multi = bool(re.search(r"[?।;].*\w|\b(and|also|aur|then)\b|और|,(?!\d)", q))
            if ACTION.search(q) and not re.search(
                r"[?।;].*\w|\b(and|also|aur|then)\b|और", q
            ):
                multi = False
            protected = (
                not q
                or (
                    forbidden(q)
                    and not (
                        forbidden(q) == "owner"
                        and product_terms(q)
                        and not ACTION.search(q)
                    )
                )
                or URGENT.search(q)
                or s.pending
                or s.awaiting
                or s.labels
                or s.card
                or s.uncertain
                or s.asking
                or s.return_offered
                or channel_change(q, None)
                and not multi
                or ACTION.search(q)
                and re.search(
                    r"\b(not|except|never|mat|nahi|instead|cancel|stop)\b|नहीं|मत ", q
                )
                or len(ACTION.findall(q)) > 1
                or re.search(
                    r"\d{4}|\b(human|agent|executive|talk to a person|dispute|english|hindi|hinglish|repeat|stop|cancel)\b|हिंदी|अंग्रेजी|रद्द",
                    q,
                )
            )
            if (
                not protected
                and not (
                    self.holding
                    and intent(q, self.holding, self.slot)
                    and not PRIVATE.search(q)
                )
                and (multi or public_only(q))
            ):
                from dialogue.evidence import turn_language

                s.language = turn_language(q, s.language)
                self.planned = True
                s.route = "writer"
                s.last_result = s.last_public = None
                parts = propose(
                    s.provider,
                    q,
                    s.language,
                    s.previous_public or self.holding,
                    s.public_history,
                )
                # Recover independently identifiable reads omitted during
                # splitting. Never infer an action or a target from a draft.
                if multi and not ACTION.search(q):
                    for clause in re.split(r"[?।;]|,(?!\d)|\b(?:and|aur|then)\b|और", q):
                        clause = clause.strip()
                        request = intent(clause)
                        if not request or request.intent not in READ_FIELDS:
                            continue
                        if any(
                            p.field == request.intent
                            and (clause in p.question or p.question in clause)
                            for p in parts
                        ):
                            continue
                        parts.append(Part(clause, "personal", None, request.intent))
                s.previous_public = " ".join(
                    p.question for p in parts if p.kind == "public"
                )
                parts.sort(key=lambda p: q.find(p.question))
                families = {team(p.question) for p in parts} - {"General"}
                for n, part in enumerate(parts, 1):
                    if (
                        part.reply
                        and part.reply.queue == "General"
                        and len(families) == 1
                        and re.search(
                            r"\b(?:its|that|this|same|discount|reduction|concession|uski|uska)\b|उसकी|उसका|उसे|छूट",
                            part.question,
                        )
                    ):
                        part = replace(
                            part, reply=replace(part.reply, queue=next(iter(families)))
                        )
                    self.items.append(
                        Question(
                            n,
                            part.question,
                            part.reply is None,
                            topic(part.question),
                            checked=part.reply,
                            field=(part.field or "unavailable")
                            if part.kind == "personal"
                            else "",
                        )
                    )
                if not self.items:
                    self.items = [
                        Question(
                            1, q, False, topic(q), checked=s.decline("unknown", team(q))
                        )
                    ]
            else:
                self.items = [
                    Question(
                        1,
                        q,
                        False,
                        "restricted enquiry"
                        if forbidden(q) or URGENT.search(q)
                        else topic(q),
                    )
                ]
        else:
            self.items = split(text)
        self.remaining = sorted(
            self.items, key=lambda i: (i.private, bool(ACTION.search(i.text)))
        )
        result = self.advance(original=text)
        if self.planned:
            s.parsed = None
            return s.finish(result)
        return result

    def execute(self, item, original):
        """Use only closed context for references. Never give personal results to the writer."""
        s = self.session
        q = item.text
        if item.checked:
            return item.checked
        if self.planned:
            from dialogue.generation import READ_FIELDS

            # No model-provided parameters, account labels or actions.
            if item.field in READ_FIELDS and not forbidden(q) and not ACTION.search(q):
                req = intent(q, self.holding, self.slot)
                if not req or req.intent != item.field:
                    req = Request(intent=item.field)
                return self.read(req, q, item)
            if item.field == "unavailable":
                return self.read(Request(intent="personal_gap"), q, item)
            if ACTION.search(q) and not forbidden(q):
                provider, s.provider = s.provider, None
                try:
                    return s.turn(q)
                finally:
                    s.provider = provider
            return s.offer(team(q))
        if (
            forbidden(q)
            or not q
            or URGENT.search(q)
            or s.pending
            or s.awaiting
            or s.labels
            or s.card
            or s.uncertain
        ):
            return s.turn(original if original is not None else q)
        request = intent(q, self.holding, self.slot)
        if request and not re.search(
            r"\b(?:switch|hindi|english|hinglish|instead|actually|cancel|stop|wait|agent|human)\b|हिंदी|अंग्रेजी|रद्द|रुक",
            q,
        ):
            return self.read(request, q, item)
        if ACTION.search(q):
            if re.search(r"\bdebit\b|डेबिट", q):
                self.holding = "debit"
                # Only propose a reversible temporary block, never infer
                # permanent intent. A trusted keypad confirmation is mandatory.
                if re.search(r"\bblock\b|ब्लॉक|बंद कर", q) and not re.search(
                    r"permanent|स्थायी|temporary|temporar|credit|क्रेडिट|lost|खो|नहीं|मत |नही|\b(?:not|mat|nahi|never|don't|except|unblock|stop|cancel|disable|enable|pos|atm|ecom|both|other)\b|\d",
                    q,
                ):
                    return s.turn("temporarily block debit card")
            return s.turn(original if original is not None else q)
        if (
            not item.private
            and self.public_subject
            and not subject(q)
            and not PRIVATE.search(q)
            and re.search(
                r"\b(?:it|that|minimum|maximum|amount|apply|online|renewal|redeem|currency|currencies|pounds|dollars|interest|tenure|rate|nominee|fees?)\b|उसमें|उसका|ब्याज|अवधि",
                q,
            )
        ):
            q = self.public_subject + " " + q
            item.text = q
            item.topic = topic(q)
        if (
            self.public_subject == "fd overdraft"
            and subject(q) == "fd"
            and re.search(r"\b(that|this|it|uska)\b", q)
        ):
            q = "overdraft " + q
        if not item.private and subject(q):
            self.public_subject = subject(q)
        return s.turn(
            q
            if q != item.text or original is None or q != redact(original)
            else original
        )

    def read(self, request, q, item):
        s = self.session
        s.timed_out = False
        s.parsed = None
        s.last_result = None
        item.private = True
        if request.intent.startswith("fd_"):
            self.holding = "fd"
        elif request.intent.startswith("cc_") or request.intent == "statement":
            self.holding = "credit"
        elif request.intent in {"switches", "debit_status", "pos_status"}:
            self.holding = "debit"
        elif request.intent in {
            "account_type",
            "account_opened",
            "balance",
            "transactions",
            "last_debit",
        }:
            self.holding = "saving"
            self.slot = request.entities.slot
        elif request.intent != "personal_gap":
            self.holding = "loan"
        s.planned_read = request
        try:
            return s.turn(q)
        finally:
            s.planned_read = None

    def resume_verified(self):
        """The queue belongs to this call, independent of the transient session cursor."""
        if self.pending_reads:
            (self.current, request), *tail = self.pending_reads
            self.pending_reads = []
            self.remaining = [item for item, _ in tail]
            return self.advance(self.session.send(request))
        reply = self.session.resume()
        return self.advance(reply) if self.current else reply

    def advance(self, resume=None, original=None):
        s = self.session
        lines = []
        sources = {}
        private = False
        last = None
        self.direct = False
        while resume or self.remaining:
            if resume:
                reply = resume
                resume = None
            else:
                self.current = self.remaining.pop(0)
                reply = self.execute(
                    self.current, original if len(self.items) == 1 else None
                )
            item = self.current
            item.outcome = status(reply.kind)
            if not self.planned and item.topic != "restricted enquiry":
                item.parts = tuple(outcomes(item.text, reply.kind))
            if reply.queue:
                chosen = canonical_team(reply.queue)
                if chosen == "General" and reply.reason not in {
                    "override",
                    "owner",
                    "secret",
                    "number",
                    "Human requested",
                }:
                    chosen = team(item.text)
                item.team = chosen
                if reply.kind == "handoff" and chosen != canonical_team(reply.queue):
                    reply = replace(reply, queue=chosen)
            else:
                item.team = None
            last = reply
            private |= reply.kind == "read"
            sources.update({p["id"]: p for p in reply.citations})
            if (
                self.planned
                and item.checked
                and reply.kind == "clarify"
                and reply.queue
            ):
                # A check failed. Offer assistance without delivering a ticket.
                lines.append(reply.text)
                continue
            if self.planned and item.checked and reply.kind == "clarify":
                self.clarifications.append(reply)
                continue
            if (
                len(self.items) > 1
                and reply.kind == "clarify"
                and not s.labels
                and not s.asking
                and not s.card
                and (self.planned or not reply.text.endswith(("?", "？")))
            ):
                item.team = team(item.text)
                self.unresolved.append(item)
                continue
            if reply.kind in {"verify", "confirm", "clarify"}:
                # Every other personal read is covered by the same verification
                # gate. No private operation is dispatched while paused.
                if reply.kind == "verify" and s.awaiting and s.active:
                    self.pending_reads = [
                        (item, s.active),
                        *((other, None) for other in self.remaining),
                    ]
                    self.remaining = []
                for other in self.remaining or [i for i, _ in self.pending_reads[1:]]:
                    other.outcome = (
                        "verify"
                        if reply.kind == "verify" and other.private
                        else "clarify"
                    )
                return replace(
                    reply,
                    text=" ".join([*lines, reply.text]),
                    citations=tuple(sources.values()),
                )
            if (
                reply.kind == "handoff"
                or not item.checked
                and reply.kind == "answer"
                and reply.queue
                and any(
                    x in reply.text for x in ("can't verify", "पुष्टि नहीं", "verify nahi")
                )
            ):
                item.team = item.team or team(item.text)
                if reply.kind == "answer":
                    leftover = Question(
                        len(self.items) + 1,
                        "",
                        False,
                        item.topic + " details",
                        "transfer",
                        item.team,
                    )
                    self.items.append(leftover)
                    self.unresolved.append(leftover)
                    if len(self.items) == 2 and not self.remaining:
                        return reply
                else:
                    self.unresolved.append(item)
                if len(self.items) > 1 and reply.kind == "handoff" and not item.checked:
                    continue
            if self.planned and reply.kind == "handoff" and item.checked:
                from dialogue.generation import unconfirmed

                lines.append(unconfirmed(s.language, None, item.text).text)
            elif not (len(self.items) > 1 and reply.kind == "handoff"):
                lines.append(reply.text)
        if self.clarifications:
            prompt = self.clarifications.pop(0)
            lines.extend(r.text for r in self.clarifications)
            self.clarifications.clear()
            return replace(
                prompt,
                text=" ".join([*lines, prompt.text]),
                citations=tuple(sources.values()),
            )
        if len(self.items) == 1:
            if (
                self.planned
                or s.product_model
                and item.private
                and reply.kind == "handoff"
                and not reply.reason
            ) and self.unresolved:
                return self.transfer(self.unresolved[0].team, lines, sources)
            return last
        if self.unresolved:
            self.choices = list(dict.fromkeys(i.team for i in self.unresolved))
            if len(self.choices) > 1:
                return self.choice(lines, sources)
            return self.transfer(self.choices[0], lines, sources)
        return Reply(
            s.language,
            "read" if private else last.kind,
            " ".join(lines),
            citations=tuple(sources.values()),
        )

    def choice(self, lines, sources):
        options = ", ".join(self.choices)
        lang = self.session.language
        prompt = {
            "en": f"Which team should I connect you to for the remaining questions, {options}?",
            "hi": f"बाकी सवालों के लिए किस टीम से जोड़ूँ, {options}?",
            "hinglish": f"Baaki sawaalon ke liye kis team se jodun, {options}?",
        }[lang]
        for i in self.unresolved:
            i.outcome = "clarify"
        return Reply(
            lang,
            "clarify",
            " ".join([*lines, prompt]),
            citations=tuple(sources.values()),
        )

    def choose(self, text):
        q = redact(text)
        if not q or forbidden(q):
            return self.start(text)
        matches = [
            name for name in self.choices if name.lower() in q or team(q) == name
        ]
        if len(matches) != 1:
            from kb.retrieve import terms

            overlaps = [
                (len(terms(q) & terms(i.text)), i.team) for i in self.unresolved
            ]
            best = max(n for n, _ in overlaps)
            candidates = {name for n, name in overlaps if n == best and n}
            return self.transfer(
                candidates.pop() if len(candidates) == 1 else "General", [], {}
            )
        return self.transfer(matches[0], [], {})

    def transfer(self, target, lines, sources):
        self.direct = True
        self.choices = []
        topics = list(
            dict.fromkeys(i.topic for i in self.unresolved if i.team == target)
        )
        reason = ", ".join(topics) or "banking enquiry"
        lines.append(
            {
                "en": f"I’ll connect you to {target} for {reason}.",
                "hi": f"{reason} के लिए आपको {target} से जोड़ती हूँ।",
                "hinglish": f"{reason} ke liye aapko {target} se jodti hoon.",
            }[self.session.language]
        )
        for item in self.unresolved:
            item.outcome = "transfer"
            item.team = target
        return Reply(
            self.session.language,
            "handoff",
            " ".join(lines),
            target,
            tuple(sources.values()),
        )

    def events(self):
        events = []
        for item in self.items:
            parts = item.parts or (item.topic,)
            for j, part in enumerate(parts):
                name = item.number if len(parts) == 1 else f"{item.number}.{j + 1}"
                events.append(item.event() | {"number": name, "topic": part})
        return events

    def summary(self):
        return [f"{item.number}. {item.topic}" for item in self.unresolved]
