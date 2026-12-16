"""Compare quoted quantities, caller conditions and directly checkable arithmetic."""

import re
from decimal import Decimal

from dialogue.cache_checks import normalize
from dialogue.conditions import numbers
from kb.facets import age
from kb.rate_slots import digits

# Hindi number words are not compositional in the same way as English tens.
_HINDI = """
दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस
बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस
तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस
चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास
पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ
साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर
सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्नासी
अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सतासी अट्ठासी नवासी
नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे
"""
_WORDS = {word: str(n) for n, word in enumerate(_HINDI.split(), 10)}
_WORDS.update(sattar="70", assi="80", nabbe="90")


def number_words(text):
    return re.sub(r"[ऀ-ॿ]+|[a-zA-Z]+", lambda m: _WORDS.get(m[0].lower(), m[0]), text)


def age_text(text):
    """Use the same multilingual number normalization on both sides of an age limit."""
    return digits(number_words(text))


def caller_age(text):
    value = age_text(text)
    explicit = age(value)
    if explicit is not None:
        return explicit
    match = re.search(
        r"(?:dad|father|mother|mom|papa|mummy|daughter|son|child|kid|पापा|पिता|माँ|माता|बेटी|बेटा)\s*(?:is |are |ki |की |का )?(\d{1,3})\b",
        value,
    )
    return int(match[1]) if match else None


def ages(text):
    value = age_text(text)
    result = set()
    if (years := caller_age(text)) is not None:
        result.add(years)
    if re.search(
        r"\bage[ds]?\b|\bold\b|child|children|minor|senior|उम्र|आयु|साल के|साल की|umar|saal ke",
        text,
        re.IGNORECASE,
    ):
        for m in re.finditer(
            r"(?<![\d.])(\d{1,3})\s*(?:year\b|years\b)|(?:age[ds]?|above|below|under|over|उम्र|आयु|umar) (?:of )?(\d{1,3})\b",
            value,
        ):
            result.add(int(m[1] or m[2]))
    return {
        (Decimal(n * factor), unit)
        for n in result
        if n <= 120
        for factor, unit in [(1, ""), (12, "month")]
    }


def quantities(text):
    text = number_words(text)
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
    text = re.sub(
        r"\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[ -](one|two|three|four|five|six|seven|eight|nine))?(?= (?:thousand|hundred|lakh|crore|saal|years?|months?))",
        lambda m: digits(m[0]),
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
    cited = quantities(quote) | ages(quote)
    inputs = set().union(*(quantities(q) for q in caller))
    for q in caller:
        inputs.update(ages(q))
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
