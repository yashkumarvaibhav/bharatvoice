"""D-071 evidence checks for the complete, pinned public corpus."""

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


TENS = {
    word: 10 * i
    for i, word in enumerate(
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"],
        2,
    )
}
ONES = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
COMPOUND = re.compile(
    r"\b("
    + "|".join(TENS)
    + r")(?:[ -]("
    + "|".join(ONES)
    + r"))?(?=\s*(?:%|percent|lakh|crore|months?|years?|days?|rupees?))",
    re.IGNORECASE,
)


def normalize(value):
    value = COMPOUND.sub(
        lambda m: str(
            TENS[m[1].lower()] + (ONES.index(m[2].lower()) + 1 if m[2] else 0)
        ),
        value,
    )
    value = normalized(
        re.sub(r"paune do saal|पौने दो साल", "21 months", value, flags=re.IGNORECASE)
    )
    value = re.sub(r"₹(\d+(?:\.\d+)?)\s*(?:[-–—]|to|से)\s*(?=\d)", r"₹\1 to ₹", value)

    # Only expand number words in quantities ("do" can also be an English verb).
    def expand(match):
        if re.match(
            r"\s*(?:to |से |[-–—]|%|rupees?|lakh|crore|month|day|year|hundred|thousand)",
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
    full = modes(passage["text"])
    for group in DIMENSIONS:
        want = asked & group
        found = (quoted & group) or (full & group) or (modes(heading) & group)
        if "callable" in group and passage.get("section") and slab(passage):
            # Some tables label the standard column only as Regular.
            # verify() independently binds its value to the requested column.
            found = group
        # A subspan can omit "non-" or a preceding direction label.
        if want and full & group and not want & full & group:
            raise Rejected("qualifier")
        if want and ((found and not want & found) or (spoken & group) - want):
            raise Rejected("qualifier")
        if len(found) > 1 and len(want) == 1:
            # Bind the value even when both directions appear in one list.
            named = []
            # A direction governs its entire column, including comma-separated slabs.
            columns = passage["text"].split("|")
            headers = (
                passage["section"][-1].split("|") if passage.get("section") else []
            )
            if (
                group == {"inward", "outward"}
                and 0 < len(headers) <= len(columns)
                and all(modes(h) & group for h in headers)
            ):
                named = [
                    v
                    for h, v in zip(headers, columns[-len(headers) :], strict=True)
                    if want & modes(h)
                ]
            if not named:
                for column in columns:
                    if len(modes(column) & group) > 1:
                        named.extend(
                            cell
                            for cell in re.split(r"[;,](?!\d)", column)
                            if want & modes(cell)
                        )
                    elif want & modes(column):
                        named.append(column)
            if named and any(
                quantities(normalize(cell)) or re.search(FREE, normalize(cell))
                for cell in named
            ):
                allowed = quantities(normalize(" ".join(named)))
                if not quantities(normalize(speech)) <= allowed or (
                    re.search(FREE, normalize(speech))
                    and not re.search(FREE, normalize(" ".join(named)))
                ):
                    raise Rejected("qualifier")


# Preserve inclusive/exclusive endpoints, units and day increments.
AMOUNT = r"(?:₹\s*|(?:Rs\.?|INR|USD|GBP|EUR)\s*)?\d[\d,]*(?:\.\d+)?"
UNIT = r"(?:months?|days?|years?|lakhs?|crores?|%|महीने|दिन|साल|लाख|करोड़)"
ENDPOINT = rf"{AMOUNT}(?:\s*{UNIT})?(?:\s+\d+\s+days?)?"
BOUND = r"(?:above(?: and equal to)?|over|less than|more than|below|up to|upto|at least|at most|[<>]=?)"
RANGE = re.compile(
    rf"(?<!\w)(?:(?:{BOUND}\s*)?{ENDPOINT}\s*(?:[-–—]|\bto\b|\bup ?to\b|से|\btak\b)\s*(?:{BOUND}\s*)?{ENDPOINT}"
    rf"|{BOUND}\s*{AMOUNT}\s*(?:lakhs?|crores?|months?|days?|years?))",
    re.IGNORECASE,
)


def render_band(passage, quote, text, scope="", lang="en"):
    if passage.get("section") and slab(passage):
        band = passage["text"].split("|")[0].strip()
        if literal(band) not in literal(quote):
            raise Rejected("range")
        # verify() already bound the rate to the quoted column. Replace a
        # spoken endpoint with the full published band. Never accept a changed range.
        rest = re.sub(re.escape(band), "", text, count=1, flags=re.IGNORECASE)
        if RANGE.search(rest):
            raise Rejected("range")
        if rest != text:
            return re.sub(re.escape(band), band, text, count=1, flags=re.IGNORECASE)
        if re.search(r"\d", re.sub(r"\d+(?:\.\d+)?\s*%", "", normalize(text))):
            rate = re.search(r"\d+(?:\.\d+)?\s*%", normalize(text))
            if not rate:
                raise Rejected("range")
            is_senior = "senior" in modes(text) or (
                senior(scope) and "regular" not in modes(text)
            )
            category = "Senior" if is_senior else "Regular"
            label = "वरिष्ठ" if is_senior else "सामान्य"
            return {
                "en": f"The {category} FD rate for {band} is {rate[0]}.",
                "hi": f"{band} के लिए {label} एफडी दर {rate[0]} है।",
                "hinglish": f"{band} ke liye {category} FD rate {rate[0]} hai.",
            }[lang]
        return text.rstrip(".।") + " (" + band + ")."
    bands = list(RANGE.finditer(quote))
    # A clipped savings-rate quote cannot silently discard its amount band.
    if not bands and "%" in normalize(text) and RANGE.search(passage.get("text", "")):
        for clause in re.split(r"[;|]|(?<=\.)\s+(?=\([a-z]\))", passage["text"]):
            if RANGE.search(clause) and literal(quote) in literal(clause):
                raise Rejected("range")
    if len(bands) > 1:
        # Never attach every band of a multi-rate row to a single rate.
        if not any(m[0] in text for m in bands):
            raise Rejected("range")
        for n, m in enumerate(bands):
            if m[0] in text:
                end = bands[n + 1].start() if n + 1 < len(bands) else len(quote)
                if not quantities(normalize(text)) <= quantities(
                    normalize(quote[m.start() : end])
                ):
                    raise Rejected("range")
        return text
    for band in bands:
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
    # Publication headings also identify variants outside the alias vocabulary.
    headings = [modes(" ".join(p.get("section", []))) for p, _, _ in rows]
    distinct = set().union(*headings) - {
        "card",
        "account",
        "fee",
        "charge",
        "rate",
        "interest",
        "annual",
        "processing",
        "loan",
        "deposit",
        "minimum",
        "maximum",
        "month",
        "year",
        "bank",
        "au",
        "balance",
    }
    variants.update(word for word in distinct if word.isalpha())
    for index, (p, quote, text) in enumerate(rows):
        values = quantities(normalize(text))
        if re.search(FREE, normalize(text)):
            values.add((0, "money"))
        if not values:
            continue
        evidence = modes(" ".join(p.get("section", [])) + " " + quote)
        labels = asked & variants
        score = len(labels & evidence)
        for dimension in (CARDS, SAVINGS, LOANS, {"fd", "rd"}, {"saving", "current"}):
            if (
                labels & dimension
                and evidence & dimension
                and not labels & evidence & dimension
            ):
                score = 0
                break
        attr = attributes(text) or attributes(q)
        if not attr:
            attr = modes(text) & {
                "minimum",
                "maximum",
                "monthly",
                "annual",
                "quarterly",
                "tenure",
                "interest",
                "deposit",
                "contribution",
                "age",
            }
        kind = (
            "fee"
            if re.search(r"fee|charge|शुल्क", text, re.IGNORECASE)
            else "rate"
            if "rate" in text.lower()
            else ""
        )
        if re.search(r"fee|charge|शुल्क", q, re.IGNORECASE) and "rate" not in q:
            kind = "fee"
            attr = attributes(text) or attributes(q)
        # Distinct requested product headings, tariff cells and conditions
        # can all legitimately have different values, even in the same row.
        spoken = modes(text)
        comparison = set()
        for dimension in (
            *DIMENSIONS,
            CARDS,
            SAVINGS,
            LOANS,
            distinct,
            {"saving", "current", "fd", "rd"},
            {"neft", "rtgs", "imps", "upi"},
            {"urban", "core", "rural", "metro"},
            {"new", "used"},
            {"first", "second", "1st", "2nd", "पहली", "दूसरी", "pehli", "dusri"},
            {
                "annual",
                "joining",
                "renewal",
                "replacement",
                "processing",
                "foreclosure",
            },
        ):
            requested = asked & dimension
            if len(requested) > 1:
                comparison.update((spoken & requested) or (evidence & requested))
        # The same amount at an inclusive endpoint and just above it
        # belongs to two different slabs. Use the source condition, not price.
        bands = tuple(
            normalize(m[0])
            for m in RANGE.finditer(quote)
            if normalize(m[0]) in normalize(text) or len(RANGE.findall(quote)) == 1
        )
        if p.get("section") and slab(p):
            bands = (normalize(p["text"].split("|")[0]),)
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
            (r"(?<![\d.])" if quote.strip()[0].isdigit() else "")
            + re.escape(literal(quote))
            + (r"(?!\d|\.\d)" if quote.strip()[-1].isdigit() else ""),
            literal(passage["text"]),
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
    if senior(q) and not {"regular", "senior"} <= requested:
        requested.add("senior")
        requested.discard("regular")
    if passage.get("section") and slab(passage):
        asked = modes(q)
        category = "senior" if "senior" in requested else "regular"
        if {"regular", "senior"} <= requested:
            selected = modes(text) & {"regular", "senior"}
            if len(selected) != 1:
                raise Rejected("qualifier")
            category = selected.pop()
        mode = "noncallable" if "noncallable" in asked else "callable"
        if {"callable", "noncallable"} <= asked:
            selected = modes(text) & {"callable", "noncallable"}
            if len(selected) != 1:
                raise Rejected("qualifier")
            mode = selected.pop()
        cells = passage["text"].split("|")
        expected = set()
        for label, cell in zip(passage["section"][-1].split("|"), cells, strict=False):
            tags = modes(label)
            if (
                category == "senior"
                and "senior" not in tags
                or category == "regular"
                and "senior" in tags
            ):
                continue
            if (
                mode == "noncallable"
                and "noncallable" not in tags
                or mode == "callable"
                and "noncallable" in tags
            ):
                continue
            expected.update(n for n, u in quantities(cell) if u == "%")
        if not expected or {n for n, u in actual if u == "%"} != expected:
            raise Rejected("senior" if category == "senior" else "qualifier")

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


def difference(left, right, proposed, lang):
    """Only two independently checked, unambiguous operands can support a delta."""
    operands = []
    for _, quote, text in (left, right):
        values = {(n, u) for n, u in quantities(normalize(text)) if u in {"money", "%"}}
        if len(values) != 1 or not values <= quantities(normalize(quote)):
            return ""
        operands.append(values.pop())
    (a, unit), (b, other) = operands
    if (
        unit != other
        or not isinstance(proposed, str)
        or not re.fullmatch(r"(?:₹\s*)?\d+(?:\.\d+)?\s*%?", normalize(proposed))
    ):
        return ""
    if quantities(normalize(proposed)) != {(abs(a - b), unit)}:
        return ""
    label = {
        "en": "Calculated difference",
        "hi": "गणना से अंतर",
        "hinglish": "Hisab se antar",
    }[lang]

    def fmt(n):
        return f"₹{n:f}" if unit == "money" else f"{n:f}%"

    delta = (
        fmt(abs(a - b))
        if unit == "money"
        else f"{abs(a - b):f} "
        + {
            "en": "percentage points",
            "hi": "प्रतिशत अंक",
            "hinglish": "percentage points",
        }[lang]
    )
    return f"{label} — {fmt(max(a, b))} − {fmt(min(a, b))} = {delta}."


def enrich(accepted, parts, lang, diagnostic):
    dated = set()
    result = {}
    for (i, j), row in accepted.items():
        p, quote, text = row
        proposal = parts[i]["claims"][j].get("difference")
        if proposal:
            prior = accepted.get((i, j - 1))
            line = difference(prior, row, proposal, lang) if prior else ""
            if line:
                text += " " + line
            else:
                diagnostic["difference_drops"] = (
                    diagnostic.get("difference_drops", 0) + 1
                )
        date = p.get("effective_date")
        if date and date not in dated:
            dated.add(date)
            text += (
                " "
                + {
                    "en": f"Effective {date}.",
                    "hi": f"{date} से लागू।",
                    "hinglish": f"{date} se lagu.",
                }[lang]
            )
        result[i, j] = (p, quote, text)
    return result
