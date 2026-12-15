"""One-turn numeric clarification, separate from proof and action confirmation."""

import re

from dialogue.answers import say
from dialogue.refusals import forbidden
from dialogue.session import redact
from kb.facets import numeric


class Readback:
    def __init__(self):
        self.pending = None
        self.confirmed = set()

    def hear(self, text, language, confidence):
        safe = redact(text)
        pending, self.pending = self.pending, None
        if not safe or forbidden(safe):
            return text, None
        if pending and re.fullmatch(
            r"(?:yes|correct|right|that's right|haan|ha|sahi|haan sahi|जी|हाँ|हां|सही|जी हाँ|जी हां)[.!। ]*",
            safe,
        ):
            original, items = pending
            self.confirmed.update(items)
            return original, None
        if pending and re.fullmatch(r"(?:no|nope|nahi|नहीं|गलत)[.!। ]*", safe):
            return "", say(
                language,
                "clarify",
                "What number did you mean?",
                "सही संख्या क्या है?",
                "Sahi number kya hai?",
            )
        normalized = numeric(safe)
        # Unscoped long digit runs are not amounts. The Session's secret
        # screen and last-four rules remain authoritative.
        values = []
        for match in re.finditer(
            r"(?<![\d.])(?:₹\s*)?\d{1,4}(?:\.\d+)?(?!\d)(?:\s*(?:lakh|crore|thousand|hundred))?(?:\s*(?:month|day|year|rupees?|%))?",
            normalized,
        ):
            value = match[0].strip()
            if value.isdigit() and value not in safe:
                continue
            if (
                len(value) == 4
                and value.isdigit()
                and not re.search("ending|last four|आखिरी", safe)
            ):
                continue
            if value not in self.confirmed and value not in values:
                values.append(value)
        if not values or confidence is not None and 0.85 <= confidence <= 1:
            return text, None
        self.pending = (safe, values)
        words = ", ".join(values)
        hi = (
            words.replace("month", "महीने")
            .replace("year", "साल")
            .replace("day", "दिन")
            .replace("lakh", "लाख")
            .replace("crore", "करोड़")
        )
        mix = (
            words.replace("month", "mahine")
            .replace("year", "saal")
            .replace("day", "din")
        )
        return "", say(
            language,
            "clarify",
            f"{words}, is that right?",
            f"{hi}, सही है?",
            f"{mix}, sahi?",
        )
