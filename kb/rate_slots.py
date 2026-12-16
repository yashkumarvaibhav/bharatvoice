"""Normalize caller words and published boundaries with the same units."""

import re
from decimal import Decimal

from kb.facets import age, numeric
from kb.retrieve import canonical

SCALES = {"crore": 10_000_000, "lakh": 100_000, "thousand": 1000, "hundred": 100}
TENS = dict(
    zip(
        ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"],
        range(20, 100, 10),
        strict=True,
    )
)


def digits(text):
    text = re.sub(
        r"paune do saal|पौने दो साल", "21 months", str(text), flags=re.IGNORECASE
    )
    for n, word in enumerate(
        [
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
        ],
        11,
    ):
        text = re.sub(r"\b" + word + r"\b", str(n), text, flags=re.IGNORECASE)
    text = re.sub("pachaas|pachas", "50", text, flags=re.IGNORECASE).replace(
        "सौ", "hundred"
    )
    text = numeric(text.replace("₹", " ₹ ").replace("सोलह", "16"))
    text = re.sub(r"\b(?:sava|sawa)\b", "1.25", text)
    text = re.sub(
        r"\b(?:a|an) (?=day|month|year|hundred|thousand|lakh|crore)", "1 ", text
    )
    text = re.sub(r"\b(\d+)0 ([1-9])\b", r"\1\2", text)
    text = re.sub(
        r"\b(" + "|".join(TENS) + r")(?: ([1-9]))?\b",
        lambda m: str(TENS[m[1]] + int(m[2] or 0)),
        text,
    )
    return text.strip()


def public_amount(match):
    value = amount(match[0])
    words = []
    for name, scale in SCALES.items():
        n, value = divmod(value, scale)
        if n:
            words.append(f"{n} {name}")
    if value or not words:
        words.append(str(value))
    return "₹" + " ".join(words)


def amount(text):
    """One amount, including additive Indian scales. Reject unexplained digits."""
    value = digits(text)
    value = re.sub(
        r"\b(?:rs\.?|inr|rupees?|rupaya|rupaye|usd|eur|cad|gbp|and|aur|plus|only)\b|₹|\$|\+|रुपया|और",
        " ",
        value,
    )
    value = re.sub(r"^\s*hundred\b", "1 hundred", value)
    value = re.sub(r"(?<=\d)\s*k\b", " thousand", value)
    value = re.sub(
        r"(\d+) hundred thousand", lambda m: f"{int(m[1]) * 100} thousand", value
    )
    tokens = re.compile(r"(\d+(?:\.\d+)?)\s*(crore|lakh|thousand|hundred)?")
    if tokens.sub("", value).strip(" ."):
        raise ValueError("amount")
    total = Decimal(0)
    previous = None
    for n, scale in tokens.findall(value):
        factor = SCALES.get(scale, 1)
        if previous is not None and factor >= previous:
            raise ValueError("ambiguous amount")
        total += Decimal(n) * factor
        previous = factor
    if previous is None or total != int(total):
        raise ValueError("amount")
    return int(total)


def duration(text):
    """Deterministic comparison key. Whole years take precedence over residual months."""
    value = digits(text)
    value = re.sub(
        r"\b(?:and|aur|plus|exactly|for|but|above|maximum)\b|और|\+", " ", value
    )
    tokens = re.compile(r"(\d+(?:\.\d+)?)\s*(year|month|day)\b")
    if tokens.sub("", value).strip(" ."):
        raise ValueError("duration")
    items = tokens.findall(value)
    if not items or len({u for _, u in items}) != len(items):
        raise ValueError("ambiguous duration")
    parts = {u: Decimal(n) for n, u in items}
    months = parts.get("year", 0) * 12 + parts.get("month", 0)
    days = parts.get("day", 0)
    if months != int(months) or days != int(days):
        raise ValueError("fractional day or month")
    return int(months // 12 * 365 + months % 12 * 30 + days)


def category(text):
    from dialogue.conditions import senior_rule

    q = canonical(str(text))
    years = age(str(text))
    if years is None and re.fullmatch(r"\d{1,3}", digits(q)):
        years = int(digits(q))
    if years is not None:
        if years > 120:
            raise ValueError("age")
        return "senior" if years >= senior_rule()[0] else "regular"
    if "senior" in q:
        return "senior"
    if re.search(r"regular|general|ordinary|standard", q):
        return "regular"
    raise ValueError("category")


def callable_mode(text):
    q = canonical(str(text))
    if re.search(
        r"non[ -]*callable|नॉन|गैर|not allowed|give up|giving up|forgo|waive|surrender|no premature|without premature|nahi|नहीं|false",
        q,
    ):
        return False
    if re.search(r"callable|premature withdrawal|early withdrawal|समय से पहले|true", q):
        return True
    raise ValueError("callability")


def direction(text):
    q = canonical(str(text))
    if re.search(r"inward|incoming|receiv|आवक|प्राप्त|aane|आने", q):
        return "inward"
    if re.search(r"outward|outgoing|sending|send|जावक|भेज|bhej", q):
        return "outward"
    raise ValueError("direction")
