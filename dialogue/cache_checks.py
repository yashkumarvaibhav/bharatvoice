"""D-066 evidence checks for the complete, pinned public corpus."""

import re

from dialogue.binding import FREE, assignments
from dialogue.conditions import normalized, numbers
from dialogue.evidence import senior
from dialogue.grounding import Rejected
from kb.facets import slab
from kb.retrieve import terms

MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*|जनवरी|फरवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|अक्टूबर|नवंबर|दिसंबर"
DATE = re.compile(
    rf"\b(?:\d{{1,4}}[-/]\d{{1,2}}[-/]\d{{1,4}}|(?:\d{{1,2}} )?(?:{MONTH}) \d{{1,4}}(?: \d{{4}})?|\d{{1,2}} (?:{MONTH}))\b"
)


def quantities(value):
    return {
        (n, unit if unit in {"money", "%"} else "") for n, unit, _ in numbers(value)
    }


def dates(value):
    value = re.sub(r",?\s+", " ", value)
    return set(DATE.findall(value.replace("/", "-")))


def verify(q, passage, quote, text):
    if not quote.strip() or quote not in passage["text"] or not text.strip():
        raise Rejected("span")
    source, speech = normalized(quote), normalized(text)
    actual = quantities(speech)
    allowed = quantities(source)
    if not actual <= allowed or re.search(
        r"₹(?!\s*\d)|(?<!\d)%", re.sub(r"\s+%", "%", speech)
    ):
        raise Rejected("quantity")
    if not dates(speech) <= dates(source):
        raise Rejected("date")

    requested = terms(q)
    if senior(q):
        requested.add("senior")
        requested.discard("regular")
    if "senior" in requested and slab(passage):
        # A quoted subspan need not contain the tenure or even the full row.
        cells = passage["text"].split("|")
        for label, cell in zip(passage["section"][-1].split("|"), cells, strict=False):
            if "senior" in terms(label) and cell.strip() in quote:
                expected = {n for n, u in quantities(cell) if u == "%"}
                if expected and {n for n, u in actual if u == "%"} != expected:
                    raise Rejected("senior")

    choices = [
        (labels, value) for labels, value in assignments(source) if labels <= requested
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
        elif not waived or any(u == "money" or not u for _, u in actual):
            raise Rejected("binding")
