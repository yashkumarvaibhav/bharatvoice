"""Constrained surface realisation. Only the trusted renderer fills the facts slot."""

import re
from dataclasses import dataclass, replace

from dialogue.answers import Reply
from dialogue.refusals import LINES, refusal

# A closed grammar also excludes spelled-out numbers and implied success.
OPENERS = {
    "en": (
        "Hello.",
        "Of course.",
        "I understand.",
        "I'm sorry to hear that.",
        "Thanks for explaining.",
    ),
    "hi": ("नमस्ते।", "ज़रूर।", "मैं समझती हूँ।", "यह सुनकर दुख हुआ।"),
    "hinglish": (
        "Namaste.",
        "Zaroor.",
        "Main samajh sakti hoon.",
        "Sorry, yeh sunkar bura laga.",
    ),
}


@dataclass(frozen=True)
class Facts:
    numbers: tuple[str, ...]
    endings: tuple[str, ...]
    products: tuple[str, ...]
    outcome: str
    citations: tuple[str, ...]

    @classmethod
    def from_reply(cls, r: Reply):
        return cls(
            tuple(re.findall(r"\d+(?:[,.]\d+)*", r.text)),
            tuple(re.findall(r"(?<!\d)[0-9]{4}(?!\d)", r.text)),
            tuple(
                re.findall(
                    r"\b(?:royale|digital|savings|loan|debit|credit|fd|pos|atm|ecom)\b|बचत|एफडी|डेबिट|क्रेडिट",
                    r.text.casefold(),
                )
            ),
            r.kind,
            tuple(p["id"] for p in r.citations),
        )


def render(reply, frame):
    if reply.reason in LINES:
        return reply
    facts = Facts.from_reply(reply)
    if reply.kind not in {"clarify", "answer", "handoff"} or facts.endings:
        return reply
    prefix, marker, tail = frame.partition("{facts}")
    if not marker or tail or prefix.strip() not in OPENERS[reply.language]:
        return reply
    candidate = replace(reply, text=prefix.strip() + " " + reply.text)
    return candidate if Facts.from_reply(candidate) == facts else reply


def render_refusal(reply, variant):
    """Closed alternatives only. Even an affirmative approved opener is unsafe here."""

    candidate = refusal(reply.language, reply.reason, reply.queue, variant)
    return (
        candidate if Facts.from_reply(candidate) == Facts.from_reply(reply) else reply
    )
