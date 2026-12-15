"""Condition extraction shared by ranking, clarification and claim verification."""

import re
from decimal import Decimal

from kb.phrasing import COUNTS, normalise
from kb.search import NUMBERS

NUM = (
    NUMBERS
    | COUNTS
    | {
        "bees": 20,
        "बीस": 20,
        "तीस": 30,
        "tees": 30,
        "पचास": 50,
        "साठ": 60,
        "पैंसठ": 65,
        "अड़सठ": 68,
        "sixty": 60,
        "sixty five": 65,
        "sixty eight": 68,
        "sixty two": 62,
        "sixty three": 63,
        "dedh": 1.5,
        "डेढ़": 1.5,
        "sawa": 1.25,
        "सवा": 1.25,
        "dhai": 2.5,
        "ढाई": 2.5,
    }
)
WORDS = re.compile(
    r"(?<![\wऀ-ॣ])(?:" + "|".join(sorted(NUM, key=len, reverse=True)) + r")(?![\wऀ-ॣ])"
)


def numeric(q):
    text = normalise(q).replace("–", "-")
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"(?<=\w)-(?=\w)", " ", text)
    text = WORDS.sub(lambda m: str(NUM[m[0]]), text)
    return re.sub(r"\b(?:days?|din)\b|दिन", "day", text)


def age(q):
    text = numeric(q)
    m = re.search(
        r"(?:\bage(?:d)?|(?:depositor|applicant|customer|holder|she|he) is|i am|i['’]m|उम्र|आयु|umar|umr)\s*(?:is |hai |है |की )?(\d{2,3})\b|\b(\d{2,3})\s*year\s*(?:old|का|की|के|पूरे|ka|ki|ke|से ऊपर)|\b(\d{2,3})\s*(?:का है|ka hai)",
        text,
    )
    if m:
        return int(next(v for v in m.groups() if v))
    return None


def tenures(q):
    text = numeric(q)
    result = []
    for m in re.finditer(
        r"(?<![\d.])(\d{1,3})\s*(month|year)(?:\s*(?:and |aur |और )?(\d+) day)?", text
    ):
        n = int(m[1])
        if m[2] == "year" and n >= 16:
            continue
        result.append(n * (12 if m[2] == "year" else 1) + bool(m[3]))
    return result


def money(q):
    text = numeric(q)
    values = []
    for m in re.finditer(
        r"(?:₹\s*|\binr |\brs\.? )?(\d+(?:\.\d+)?)\s*(lakh|crore|thousand|rupees?)?\b",
        text,
    ):
        if m[2] or re.match(r"₹|inr|rs", m[0]):
            values.append(
                Decimal(m[1])
                * {"lakh": 100000, "crore": 10000000, "thousand": 1000}.get(m[2], 1)
            )
    return values


def slab(p):
    return (
        "tenure |" in p["section"][-1].lower()
        and "fixed deposit" in p["section"][0].lower()
    )


def covers(p, term):
    """Whole-month endpoint; a one-day increment moves into the next band."""
    band = numeric(p["text"].split("|")[0])
    nums = [int(x) for x in re.findall(r"(\d+) month", band)]
    if not nums:
        return False
    lo = 0 if band.startswith("7 day") else nums[0]
    if re.search(r"month \d+ day", band) and not band.startswith("7 day"):
        lo += 1
    return lo <= term <= nums[-1] - int("less than" in band)
