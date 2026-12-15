"""D-066 evidence checks for the complete, pinned public corpus."""

import re

from dialogue.binding import FREE, assignments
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

    return WORDS.sub(expand, value)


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


def verify(q, passage, quote, text):
    if not quote.strip() or quote not in passage["text"] or not text.strip():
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

    requested = terms(q)
    if senior(q):
        requested.add("senior")
        requested.discard("regular")
    if "senior" in requested and passage.get("section") and slab(passage):
        # A quoted subspan need not contain the tenure or even the full row.
        cells = passage["text"].split("|")
        for label, cell in zip(passage["section"][-1].split("|"), cells, strict=False):
            if "senior" in terms(label) and cell.strip() in quote:
                expected = {n for n, u in quantities(cell) if u == "%"}
                if expected and {n for n, u in actual if u == "%"} != expected:
                    raise Rejected("senior")

    choices = [
        (labels, value)
        for labels, value in assignments(source, implicit=True)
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
