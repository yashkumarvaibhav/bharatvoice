"""Per-call SIMULATED request plan. The bank remains reachable only via Session.submit."""

from dataclasses import replace

from dialogue.answers import Reply
from dialogue.claims import team
from dialogue.questions import ACTION, split, status
from dialogue.session import redact


class Conversation:
    def __init__(self, session):
        self.session = session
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
                reply = s.turn(
                    original
                    if len(self.items) == 1 and original is not None
                    else self.current.text
                )
            item = self.current
            last = reply
            item.outcome = status(reply.kind)
            item.team = reply.queue
            private |= reply.kind == "read"
            sources.update({p["id"]: p for p in reply.citations})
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
                item.team = reply.queue or team(item.text)
                self.unresolved.append(item)
                if len(self.items) > 1 and reply.kind == "handoff":
                    continue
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
        return [i.event() for i in self.items]

    def summary(self):
        return [f"{item.number}. {item.topic}" for item in self.unresolved]
