"""Per-call SIMULATED request plan. The bank remains reachable only via Session.submit."""

import re
from dataclasses import replace

from dialogue.answers import Reply
from dialogue.holdings import intent
from dialogue.questions import (
    ACTION,
    PRIVATE,
    URGENT,
    outcomes,
    split,
    status,
    subject,
    topic,
)
from dialogue.refusals import forbidden
from dialogue.session import redact
from dialogue.teams import canonical_team, team


class Conversation:
    def __init__(self, session):
        self.session = session
        self.holding = self.public_subject = ""
        self.slot = None
        self.items = []
        self.current = None
        self.remaining = []
        self.unresolved = []
        self.choices = []
        self.direct = False

    def reset(self):
        self.items = []
        self.remaining = []
        self.unresolved = []
        self.current = None
        self.direct = False
        self.choices = []

    def start(self, text):
        self.reset()
        self.items = split(text)
        self.remaining = sorted(
            self.items, key=lambda i: (i.private, bool(ACTION.search(i.text)))
        )
        return self.advance(original=text)

    def execute(self, item, original):
        """Use only closed context for references. Never give personal results to the writer."""
        s = self.session
        q = item.text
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
            else:
                self.holding = "loan"
            s.planned_read = request
            try:
                return s.turn(q)
            finally:
                s.planned_read = None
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
                len(self.items) > 1
                and reply.kind == "clarify"
                and not s.labels
                and not s.asking
                and not s.card
                and not reply.text.endswith(("?", "？"))
            ):
                item.team = team(item.text)
                self.unresolved.append(item)
                continue
            if reply.kind in {"verify", "confirm", "clarify"}:
                # Every other personal read is covered by the same verification
                # gate. No private operation is dispatched while paused.
                for other in self.remaining:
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
                or reply.kind == "answer"
                and reply.queue
                and any(
                    x in reply.text for x in ("can't verify", "पुष्टि नहीं", "verify nahi")
                )
            ):
                item.team = item.team or team(item.text)
                if reply.kind == "answer":
                    from dialogue.questions import Question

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
                if len(self.items) > 1 and reply.kind == "handoff":
                    continue
            if not (len(self.items) > 1 and reply.kind == "handoff"):
                lines.append(reply.text)
        if len(self.items) == 1:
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
        if not q or forbidden(q) or ACTION.search(q) or URGENT.search(q):
            return self.start(text)
        matches = [
            name for name in self.choices if name.lower() in q or team(q) == name
        ]
        if len(matches) != 1:
            return self.choice([], {})
        return self.transfer(matches[0], [], {})

    def transfer(self, target, lines, sources):
        self.direct = True
        self.choices = []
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
