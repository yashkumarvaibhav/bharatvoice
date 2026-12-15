"""Bind spoken tariffs to the requested attribute and the applicable exception."""

import re

from dialogue.conditions import CARDS, LOANS, SAVINGS, bind_columns, normalized, numbers
from dialogue.grounding import Rejected
from kb.facets import slab
from kb.retrieve import canonical, terms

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
FREE = r"\b(?:no fees?|nil|free|zero(?: [a-z ]{0,22}fees?)?)\b|निःशुल्क|मुफ्त|शुल्क नहीं|fees? nahi|fees? नहीं|कोई fees? नहीं"
VALUE = re.compile(r"₹\s*[\d,]+(?:\.\d+)?|\d+(?:\.\d+)?\s*%|" + FREE)


def attributes(value):
    return {
        k
        for k, pattern in ATTRIBUTES.items()
        if re.search(pattern, value, re.IGNORECASE)
    }


def assignments(original, *, implicit=False):
    """Read both 'value for A, B' lists and 'A: value, B: value' tariffs."""
    matches = list(VALUE.finditer(original))
    if len(matches) < 2:
        return
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(original)
        tail = original[m.end() : end]
        if re.match(r"\s+for\b", tail):
            group = re.split(r"[).;|]", tail)[0]
            shared = terms(original[: matches[0].start()]) & LABELS
        else:
            start = matches[i - 1].end() if i else 0
            left = re.split(r"[;,|()]", original[start : m.start()])[-1]
            if not implicit and not re.search(r"[:=–-]\s*$", left):
                continue
            group = left
            shared = set()
        for item in re.split(r",|&|\band\b|/", group):
            labels = terms(item) & LABELS
            if labels:
                yield labels - shared or labels, m[0]


def tariffs(q, row, text):
    # Parse the original passage, even when a literal subspan omits an exception.
    requested = terms(q) & LABELS
    spoken = terms(text) & LABELS
    for distinct, value in assignments(normalized(row)):
        if not (distinct <= requested or distinct <= spoken):
            continue
        if (
            requested
            and spoken
            and (distinct <= requested) != (distinct <= spoken)
            and spoken - requested
        ):
            raise Rejected("variant")
        expected = {(v, u) for v, u, _ in numbers(value)}
        actual = {(v, u) for v, u, _ in numbers(text)}
        waived = bool(re.search(FREE, normalized(text)))
        if expected:
            if actual != expected or waived and any(v for v, _ in expected):
                raise Rejected("binding")
        elif actual or not waived:
            raise Rejected("binding")


def modes(value):
    return terms(
        re.sub(r"(?:non|नॉन|गैर)[ -]*callable", "noncallable", canonical(value))
    )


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
    if not slab(p):
        for axis in ({"regular", "senior"}, {"callable", "noncallable"}):
            wanted = modes(q) & axis
            evidence = modes(heading + " " + quote) & axis
            if wanted and (
                modes(text) & axis - wanted or evidence and not evidence & wanted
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
    if want and len(attributes(quote)) > 1:
        groups = re.split(r"[;|]|(?<!\d)\.\s+", quote)
        matching = [g for g in groups if attributes(g) & want]
        if not matching or any(attributes(g) - want for g in matching):
            raise Rejected("attribute")
        values = {(v, u) for g in matching for v, u, _ in numbers(g)}
        if any((v, u) not in values for v, u, _ in numbers(text)):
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
        bind_columns(q, {"page": None} | p, p["text"], "", text)
    tariffs(q, p["text"], text)


def missing_comparison(q, text):
    keys = terms(q)
    if {"processing", "interest"} <= keys and not {"processing", "interest"} <= terms(
        text
    ):
        return True
    if {"minimum", "maximum"} <= keys and len({v for v, _, _ in numbers(text)}) < 2:
        return True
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
