"""D-066 evidence checks for the complete, pinned public corpus."""

import re

from dialogue.binding import FREE, assignments, modes
from dialogue.conditions import normalized, numbers
from dialogue.evidence import senior
from dialogue.grounding import Rejected
from kb.facets import NUM, WORDS, slab
from kb.retrieve import terms

MONTHS = {
    name: str(i)
    for names in (
        "january february march april may june july august september october november december",
        "jan feb mar apr may jun jul aug sep oct nov dec",
        "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर",
    )
    for i, name in enumerate(names.split(), 1)
}
MONTH = "|".join(MONTHS)
DATE = re.compile(
    rf"(?<!\w)(?:\d{{1,4}}[-/]\d{{1,2}}[-/]\d{{1,4}}|(?:\d{{1,2}} )?(?:{MONTH}) \d{{1,4}}(?: \d{{4}})?|\d{{1,2}} (?:{MONTH}))(?!\w)"
)


def normalize(value):
    value = normalized(value)

    # Only expand number words in quantities ("do" can also be an English verb).
    def expand(match):
        if re.match(
            r"\s*(?:%|rupees?|lakh|crore|month|day|year|hundred|thousand)",
            value[match.end() :],
        ):
            return str(NUM[match[0]])
        return match[0]

    value = WORDS.sub(expand, value)
    value = re.sub(r"\b(lakh|crore)s\b", r"\1", value)
    return re.sub(
        r"(\d+(?:\.\d+)?)\s*(?:[-–—]|to|से)\s*(₹?\s*\d+(?:\.\d+)?)\s*(lakh|crore|%)",
        r"\1 \3 to \2 \3",
        value,
    )


def quantities(value):
    return {
        (n, unit if unit in {"money", "%"} else "") for n, unit, _ in numbers(value)
    }


def date_key(match):
    fields = re.split(r"[ /-]", match[0])
    if fields[0] in MONTHS and len(fields) == 3:
        fields[0], fields[1] = fields[1], fields[0]
    elif len(fields[0]) == 4 and fields[0].isdigit():
        fields.reverse()
    return "/".join(str(int(MONTHS.get(f, f))) for f in fields)


def dates(value):
    value = re.sub(r",?\s+", " ", value)
    return {date_key(m) for m in DATE.finditer(value)}


def literal(text):
    text = text.translate(str.maketrans("“”‘’", "\"\"''"))
    text = re.sub(r"\b(?:[Rr][Ss]\.?|INR)(?=\s*\d)", "₹", text)
    text = re.sub(r"₹\s+", "₹", text)
    text = re.sub(r"(?<=\d),(?=(?:\d{2},)*\d{3}(?!\d))", "", text)
    return " ".join(text.split())


DIMENSIONS = (
    {"inward", "outward"},
    {"credit", "debit"},
    {"domestic", "nre", "nro"},
    {"callable", "noncallable"},
    {"regular", "senior"},
)


def qualifiers(q, passage, quote, speech):
    asked = modes(q)
    if senior(q):
        asked.add("senior")
    heading = " ".join(passage.get("section", []))
    spoken = modes(speech)
    quoted = modes(quote)
    for group in DIMENSIONS:
        want = asked & group
        found = (quoted & group) or (modes(heading) & group)
        if want and ((found and not want & found) or (spoken & group) - want):
            raise Rejected("qualifier")
        if len(found) > 1 and len(want) == 1:
            # Bind the value even when both directions appear in one list.
            cells = re.split(r"[;|,](?!\d)", quote)
            named = [cell for cell in cells if want & modes(cell)]
            if named and any(
                quantities(normalize(cell)) or re.search(FREE, normalize(cell))
                for cell in named
            ):
                allowed = quantities(normalize(" ".join(named)))
                if not quantities(normalize(speech)) <= allowed:
                    raise Rejected("qualifier")


# Preserve inclusive/exclusive endpoints, units and day increments.
RANGE = re.compile(
    r"(?<!\w)(?:₹\s*|Rs\.?\s*|INR\s*)?\d[\d,]*(?:\.\d+)?(?:\s*(?:months?|days?|years?|lakh[s]?|crore[s]?|%|महीने|दिन|साल|लाख|करोड़))?(?:\s+\d+\s+days?)?\s*(?:[-–—]|\bto\b|से|\btak\b)\s*(?:(?:less than|below|up to|<)\s*)?(?:₹\s*|Rs\.?\s*|INR\s*)?\d[\d,]*(?:\.\d+)?(?:\s*(?:months?|days?|years?|lakh[s]?|crore[s]?|%|महीने|दिन|साल|लाख|करोड़))?",
    re.IGNORECASE,
)


def render_band(passage, quote, text):
    if passage.get("section") and slab(passage):
        band = passage["text"].split("|")[0].strip()
        if literal(band) not in literal(quote):
            raise Rejected("range")
        # Never speak a generated FD boundary. Preserve only the rate and labels.
        if band in text:
            return text
        if re.search(r"\d", re.sub(r"\d+(?:\.\d+)?\s*%", "", normalize(text))):
            raise Rejected("range")
        return band + " — " + text
    for band in RANGE.finditer(quote):
        if band[0] in text:
            continue
        if normalize(band[0]) in normalize(text):
            text = re.sub(
                re.escape(band[0]),
                lambda _, value=band[0]: value,
                text,
                flags=re.IGNORECASE,
            )
            if band[0] in text:
                continue
        if quantities(normalize(band[0])) & quantities(normalize(text)) or re.search(
            r"above|below|less than|more than|up to|over|under|से कम|से अधिक",
            text,
            re.IGNORECASE,
        ):
            raise Rejected("range")
        text = band[0] + " — " + text
    return text


def conflicts(q, rows):
    """Resolve conflicting values only within the same requested tariff or rate."""
    from dialogue.binding import attributes
    from dialogue.conditions import CARDS, LOANS, SAVINGS

    asked = modes(q)
    groups = {}
    variants = (
        CARDS
        | SAVINGS
        | LOANS
        | set.union(*DIMENSIONS)
        | {"saving", "current", "fd", "rd", "neft", "rtgs", "imps", "upi"}
    )
    for index, (p, quote, text) in enumerate(rows):
        values = quantities(normalize(text))
        if re.search(FREE, normalize(text)):
            values.add((0, "money"))
        if not values:
            continue
        evidence = modes(" ".join(p.get("section", [])) + " " + quote)
        labels = asked & variants
        score = len(labels & evidence)
        attr = attributes(text) or attributes(q)
        kind = (
            "fee"
            if re.search(r"fee|charge|शुल्क", text, re.IGNORECASE)
            else "rate"
            if "rate" in text.lower()
            else ""
        )
        if re.search(r"fee|charge|शुल्क", q, re.IGNORECASE) and not "rate" in q:
            kind = "fee"
        comparison = set()
        for dimension in (
            *DIMENSIONS,
            CARDS,
            SAVINGS,
            LOANS,
            {"saving", "current", "fd", "rd"},
            {"neft", "rtgs", "imps", "upi"},
        ):
            if len(asked & dimension) > 1:
                comparison.update((modes(text) & dimension) or (evidence & dimension))
        bands = tuple(RANGE.findall(quote))
        key = (frozenset(attr), kind, frozenset(comparison), bands)
        groups.setdefault(key, []).append((index, score, values))
    rejected = set()
    for group in groups.values():
        if len({frozenset(v) for _, _, v in group}) <= 1:
            continue
        top = max(score for _, score, _ in group)
        winners = [i for i, score, _ in group if score == top and score]
        rejected.update(i for i, _, _ in group if len(winners) != 1 or i not in winners)
    return rejected


def verify(q, passage, quote, text):
    if (
        not quote.strip()
        or not re.search(
            r"(?<!\d)" + re.escape(literal(quote)) + r"(?!\d)", literal(passage["text"])
        )
        or not text.strip()
    ):
        raise Rejected("span")
    source, speech = normalize(quote), normalize(text)
    if not dates(speech) <= dates(source):
        raise Rejected("date")
    actual = quantities(DATE.sub(" ", re.sub(r",?\s+", " ", speech)))
    allowed = quantities(source)
    if not actual <= allowed or re.search(
        r"₹(?!\s*\d)|(?<!\d)%", re.sub(r"\s+%", "%", speech)
    ):
        raise Rejected("quantity")

    qualifiers(q, passage, quote, text)
    requested = terms(q)
    if senior(q):
        requested.add("senior")
        requested.discard("regular")
    if "senior" in requested and passage.get("section") and slab(passage):
        # A quoted subspan need not contain the tenure or even the full row.
        cells = passage["text"].split("|")
        for label, cell in zip(passage["section"][-1].split("|"), cells, strict=False):
            if "senior" in terms(label) and literal(cell) in literal(quote):
                expected = {n for n, u in quantities(cell) if u == "%"}
                if expected and {n for n, u in actual if u == "%"} != expected:
                    raise Rejected("senior")

    choices = [
        (labels, value)
        for labels, value in assignments(normalize(passage["text"]), implicit=True)
        if labels <= requested
    ]
    if len(choices) > 1:
        named = [(labels, value) for labels, value in choices if labels <= terms(text)]
        choices = named or choices
    for _, value in choices:
        expected = quantities(value)
        waived = bool(re.search(FREE, speech))
        if expected:
            units = {u for _, u in expected}
            if (
                {(n, u) for n, u in actual if u in units} != expected
                or waived
                and any(n for n, _ in expected)
            ):
                raise Rejected("binding")
        elif not waived or actual:
            raise Rejected("binding")
