"""Bind spoken tariffs to the requested attribute and the applicable exception."""

import re

from dialogue.conditions import CARDS, LOANS, SAVINGS, bind_columns, normalized, numbers
from dialogue.grounding import Rejected
from kb.facets import slab
from kb.retrieve import terms

ATTRIBUTES = {
    "foreclosure": r"fore[ -]?clos|pre[ -]?clos|early (?:loan )?clos|फोरक्लो|समय से पहले.*बंद",
    "processing": r"process(?:ing)? (?:fee|charge)|processing|प्रोसेसिंग",
    "prepayment": r"pre[ -]?pay|part[ -]?pay|प्रीपेमेंट",
    "replacement": r"replacement|reissue|रिप्लेसमेंट",
    "markup": r"mark[ -]?up|forex|मार्कअप",
    "joining": r"joining|जॉइनिंग",
    "renewal": r"renewal|नवीनीकरण",
    "late payment": r"late (?:payment|fee)|overdue charge|विलंब शुल्क",
    "cash advance": r"cash advance|cash withdrawal",
    "lounge": r"lounge|लाउंज",
}
LABELS = (
    CARDS
    | SAVINGS
    | {
        "saving",
        "current",
        "chartered",
        "secretary",
        "business",
        "nre",
        "nro",
        "regular",
        "senior",
        "domestic",
    }
)
FREE = r"\b(?:no fees?|nil|free|zero(?: [a-z ]{0,22}fees?)?)\b|निःशुल्क|मुफ्त|शुल्क नहीं|fees? nahi"
VALUE = re.compile(r"₹\s*[\d,]+(?:\.\d+)?|\d+(?:\.\d+)?\s*%|" + FREE)


def attributes(value):
    return {
        k
        for k, pattern in ATTRIBUTES.items()
        if re.search(pattern, value, re.IGNORECASE)
    }


def tariffs(q, row, text):
    # Parse the original passage, even when a literal subspan omits an exception.
    original = normalized(row)
    matches = list(VALUE.finditer(original))
    if len(matches) < 2:
        return
    requested = terms(q) & LABELS
    spoken = terms(text) & LABELS
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(original)
        tail = original[m.end() : end]
        if not re.match(r"\s+for\b", tail):
            continue
        group = re.split(r"[).;|]", tail)[0]
        for item in re.split(r",|&|\band\b|/", group):
            labels = terms(item) & LABELS
            if not labels:
                continue
            # Generic product words shared by all branches do not identify a branch.
            distinct = labels - (terms(original[: matches[0].start()]) & labels)
            if not distinct:
                distinct = labels
            if not (distinct <= requested or distinct <= spoken):
                continue
            if (
                requested
                and spoken
                and (distinct <= requested) != (distinct <= spoken)
                and spoken - requested
            ):
                raise Rejected("variant")
            expected = {(v, u) for v, u, _ in numbers(m[0])}
            actual = {(v, u) for v, u, _ in numbers(text)}
            waived = bool(re.search(FREE, normalized(text)))
            if (
                expected
                and (actual != expected or waived and any(v for v, _ in expected))
            ) or (not expected and (actual or not waived)):
                raise Rejected("binding")


def bind(q, p, quote, text):
    requested = terms(q)
    spoken = terms(text)
    heading = " ".join(p["section"])
    source = terms(heading + " " + quote)
    for axis in (
        CARDS,
        LOANS,
        {"saving", "current", "salary"},
        {"debit", "credit"},
        {"new", "used"},
        {"nre", "nro", "domestic"},
        SAVINGS - {"value"},
    ):
        wanted = requested & axis
        if wanted and (spoken & axis - wanted or source & axis and not wanted & source):
            raise Rejected("variant")
    for axis in ({"regular", "senior"}, {"callable", "noncallable"}):
        if slab(p):
            break

        def labels(value, axis=axis):
            return (
                terms(
                    re.sub(
                        r"non[ -]*callable", "noncallable", value, flags=re.IGNORECASE
                    )
                )
                & axis
            )

        wanted = labels(q)
        if wanted and (
            (labels(text) - wanted)
            or (
                labels(heading + " " + quote)
                and not labels(heading + " " + quote) & wanted
            )
        ):
            raise Rejected("condition")
    if (
        not slab(p)
        and "page" in p
        and not ("debit" in source and "annual" in requested and "fee" in requested)
    ):
        from dialogue.claims import attribute

        attribute(q, p, quote)
    want = attributes(q)
    said = attributes(text)
    evidence = attributes(heading + " " + quote)
    if want and not want & evidence or said - evidence or want and said - want:
        raise Rejected("attribute")
    if "interest" in requested and not want and "processing" in said:
        raise Rejected("attribute")
    if (
        "interest" in requested
        and "processing" in evidence
        and "interest" not in source
        and "rate" not in source
    ):
        raise Rejected("attribute")
    if slab(p):
        if want:
            raise Rejected("attribute")
        return
    if "processing" in heading.lower() and "|" in p["text"]:
        if quote != p["text"]:
            raise Rejected("column")
        col = -1 if "processing" in want else -2
        allowed = {(v, u) for v, u, _ in numbers(quote.split("|")[col])}
        if any((v, u) not in allowed for v, u, _ in numbers(text)):
            raise Rejected("column")
    if "|" in p["text"]:
        bind_columns(q, p, p["text"], "", text)
    tariffs(q, p["text"], text)


def missing_comparison(q, text):
    keys = terms(q)
    if not re.search(
        r"\b(?:compare|versus|vs|both|difference|dono|farak)\b|तुलना|अंतर|दोनों",
        q,
        re.IGNORECASE,
    ):
        return False
    for axis in (
        CARDS,
        LOANS,
        SAVINGS,
        {"fd", "rd", "saving", "current"},
        {"regular", "senior"},
        {"debit", "credit"},
        {"nre", "nro", "domestic"},
    ):
        if len(keys & axis) > 1 and not keys & axis <= terms(text):
            return True
    return False
