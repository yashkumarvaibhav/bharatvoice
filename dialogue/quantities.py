"""Compare quoted quantities, caller conditions and directly checkable arithmetic."""

import re
from decimal import Decimal

from dialogue.cache_checks import normalize
from dialogue.conditions import numbers
from kb.facets import age
from kb.rate_slots import digits


def quantities(text):
    text = re.sub(
        r"(\d+(?:\.\d+)?) million\b",
        lambda m: str(Decimal(m[1]) * 10) + " lakh",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"(?<=rupees )a (?=year|month)", "per ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bpratishat\b", "%", text.casefold())
    text = re.sub(
        r"\b(a|one|two|three|four|five|six|seven|eight|nine) and a half",
        lambda m: str(Decimal(digits("one" if m[1] == "a" else m[1])) + Decimal(".5")),
        text,
    )
    text = re.sub(
        r"(\d+) (?:रुपये|rupees?) (\d{1,2}) (?:पैसे|paise)",
        lambda m: f"{m[1]}.{m[2]:0>2} rupees",
        text,
    )
    text = re.sub(
        r"\b(?:a|an) (?=year|month|day|hundred|thousand|lakh|crore)", "1 ", text
    )
    text = re.sub(r"\b(?:inr|rs\.?)\s*(\d+) cr\b", r"\1 crore", text)
    text = re.sub(
        r"\b(\w+) (?=(?:successful |alag )?(?:transactions?|redemptions?|visits?|times|payments?|attempts?|successful))",
        lambda m: digits(m[1]) + " ",
        text,
    )
    result = set()
    text = re.sub(
        r"(\d+)\s*(?:to|se|से|-)\s*(\d+) (month|year|day)\b",
        r"\1 \3 to \2 \3",
        normalize(text),
    )
    for value, unit, _ in numbers(text):
        if unit == "year":
            result.add((value * 12, "month"))
        else:
            result.add((value, unit))
    return result


def supported(spoken, quote, caller):
    values = quantities(spoken)
    cited = quantities(quote)
    inputs = set().union(*(quantities(q) for q in caller))
    for q in caller:
        if (years := age(q)) is not None:
            inputs.update({(Decimal(years), ""), (Decimal(years * 12), "month")})
    # Percentages are outputs, never licensed by a caller's suggestion.
    inputs = {pair for pair in inputs if pair[1] != "%"}
    rates = {v for v, u in cited if u == "%"}
    amounts = {v for v, u in inputs if u == "money"}
    derived = set()
    if re.search(r"point|अंक|difference|अंतर", spoken, re.IGNORECASE):
        derived.update((abs(a - b), "%") for a in rates for b in rates if a != b)
    if re.search(r"%|percent|प्रतिशत|pratishat", quote, re.IGNORECASE):
        derived.update((a * b / 100, "money") for a in amounts for b in rates)
    if re.search(r"\bper\b|each|प्रति", quote, re.IGNORECASE):
        derived.update(
            (a * b, "money")
            for a, u in inputs
            if not u and a == int(a) and 0 < a <= 100
            for b, w in cited
            if w == "money"
        )

    def matches(pair, source):
        v, u = pair
        return pair in source or (
            u in ("", "money") and (v, "" if u else "money") in source
        )

    restated = {
        pair for pair in values if matches(pair, inputs) and not matches(pair, cited)
    }
    missing = {pair for pair in values - restated - derived if not matches(pair, cited)}
    return values - restated - derived, missing
