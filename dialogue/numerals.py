"""Bind public numbers to complete spans in the privacy-cleared utterance."""

import re
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache

from dialogue.quantities import age_text
from kb.rate_slots import SCALES, TENS

TOKEN = re.compile(r"\d+(?:,\d+)*(?:\.\d+)?|[a-z]+|[ऀ-ॣ॰-ॿ]+|[^\s]", re.IGNORECASE)
MONEY = {
    "₹",
    "rs",
    "inr",
    "rupees",
    "rupaya",
    "रुपया",
    "रुपए",
    "dollar",
    "dollars",
    "usd",
    "eur",
    "cad",
    "gbp",
    "डॉलर",
    "यूरो",
    "euro",
    "euros",
    "pounds",
    "$",
}
PERIOD = {"month", "day", "year"}
PERCENT = {"%", "percent", "percentage", "pratishat", "प्रतिशत", "फीसदी"}
COUNTS = {
    "times",
    "time",
    "बार",
    "baar",
    "transactions",
    "transfers",
    "lockers",
    "लॉकर",
}
ALIASES = {
    "half": "0.5",
    "adha": "0.5",
    "aadha": "0.5",
    "आधा": "0.5",
    "आधे": "0.5",
    "twice": "2",
    "thrice": "3",
    "once": "1",
    "painsath": "65",
    "saath": "60",
    "sath": "60",
    "baasath": "62",
    "lacs": "lakh",
    "lac": "lakh",
    "k": "thousand",
    "cr": "crore",
}
LESS = re.compile(
    r"\b(?:less|fewer|reduce|decrease|subtract|minus|kam|ghata\w*)\b|कम|घटा"
)
MORE = re.compile(
    r"\b(?:increase|raise|add|plus|more|extra|additional|zyada|aur badha\w*|badha\w*|jod\w*)\b|जोड़|और बढ़|बढ़|अधिक|ज्यादा|\+"
)
AGE = re.compile(
    r"(?:\bage[ds]?|\b(?:umar|umr)|उम्र|आयु|i am|i['’]m|(?:dad|mom|father|mother|child|customer|depositor|papa|mummy|applicant|पापा|पिता|माँ) (?:is|की|का|ki|ka))\s*(?:(?:is|of|hai|है|की)\s*)?[:=]?\s*$"
)


@dataclass(frozen=True)
class Number:
    start: int
    end: int
    kind: str
    value: Decimal
    unit: str = ""

    def span(self, text):
        return text[self.start : self.end]


@lru_cache(maxsize=384)
def word(token):
    # Cache vocabulary only, never a caller utterance or a digit sequence.
    return ALIASES.get(token, age_text(token))


def normal(t):
    if t[0].isdigit():
        if "," in t and not re.fullmatch(
            r"\d{1,3}(?:,\d{2})*,\d{3}(?:\.\d+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?", t
        ):
            return "unparsed"
        return str(Decimal(t.replace(",", "")))
    return word(t) if t.isalpha() or t[0] >= "ऀ" else t


def scan(text):
    """Preserve source offsets even when one spoken number has several tokens."""
    tokens = list(TOKEN.finditer(text.lower()))
    raw = [t[0] for t in tokens] + [""] * 8
    w = [normal(t[0]) for t in tokens] + [""] * 8

    def numeric(i):
        return bool(re.fullmatch(r"\d+(?:\.\d+)?", w[i]))

    def atom(i):
        if w[i] == "0.5" and w[i + 1] == "a" and w[i + 2] in PERIOD:
            return Decimal(".5"), i + 2
        if w[i] in ("paune", "पौने") and numeric(i + 1):
            return Decimal(w[i + 1]) - Decimal(".25"), i + 2
        if w[i] in ("a", "an") and (
            w[i + 1] in MONEY | PERIOD | SCALES.keys() or w[i + 1] == "0.5"
        ):
            return (Decimal(".5"), i + 2) if w[i + 1] == "0.5" else (Decimal(1), i + 1)
        if not numeric(i):
            return None, i
        n = Decimal(w[i])
        j = i + 1
        if raw[i] in TENS:
            k = j + (w[j] == "-")
            if numeric(k) and 0 < int(Decimal(w[k])) < 10:
                n += Decimal(w[k])
                j = k + 1
        if w[j : j + 3] == ["and", "a", "0.5"]:
            n += Decimal(".5")
            j += 3
        if w[j] in ("point", "दशमलव") and numeric(j + 1):
            n += Decimal("0." + w[j + 1])
            j += 2
        return n, j

    out = []
    i = 0
    while i < len(tokens):
        start = i
        prefix = w[i] in MONEY
        if prefix:
            i += 1
            if w[i] == ".":
                i += 1
        n, j = atom(i)
        if n is None:
            i = start + 1
            continue
        scaled = False
        total = Decimal(0)
        while w[j] in SCALES:
            scaled = True
            factor = SCALES[w[j]]
            j += 1
            if factor == 100 and w[j] == "thousand":
                n *= 100
                continue
            total += n * factor
            n = Decimal(0)
            k = j + (w[j] in ("and", "aur", "और"))
            extra, end = atom(k)
            if (
                extra is None
                or w[end] in PERIOD | COUNTS | PERCENT
                or raw[k] in ("twice", "thrice", "once")
            ):
                break
            if w[end] in SCALES and SCALES[w[end]] >= factor:
                if factor == 100 and w[end] == "thousand":
                    n += total + extra
                    total = Decimal(0)
                    j = end
                    continue
                break
            if k != j and (w[end] in SCALES or w[end] in MONEY):
                break
            if extra >= factor:
                break
            n, j = extra, end
        n += total
        kind = "amount" if prefix or scaled else "scalar"
        unit = ""
        if w[j] in ("us", "british", "canadian") and w[j + 1] in MONEY:
            j += 1
        if w[j] in MONEY and (w[j] not in ("₹", "$") or not numeric(j + 1)):
            kind = "amount"
            j += 1
        elif w[j] in PERCENT:
            kind = "percentage"
            j += 1
        elif w[j : j + 2] == ["per", "cent"]:
            kind = "percentage"
            j += 2
        elif w[j] in COUNTS or raw[i] in ("twice", "thrice", "once"):
            kind = "quantity"
            j += int(w[j] in COUNTS)
        elif kind == "scalar":
            k = j + (
                w[j]
                in (
                    "more",
                    "less",
                    "extra",
                    "additional",
                    "aur",
                    "और",
                    "-",
                    "kam",
                    "कम",
                )
            )
            if w[k] in PERIOD:
                unit = w[k]
                kind = "tenure"
                j = k + 1
            elif (
                w[j] in ("and", "aur", "और", "or", "या")
                and numeric(j + 1)
                and w[j + 2] in PERIOD
            ):
                kind, unit = "tenure", w[j + 2]
            if unit in ("", "year") and (
                AGE.search(text[: tokens[start].start()].lower())
                or unit == "year"
                and (
                    w[j] == "old"
                    or w[j : j + 2] == ["-", "old"]
                    or n >= 16
                    and w[j] in ("ka", "ke", "ki", "का", "की", "के")
                    and w[j + 1] not in ("liye", "लिए")
                )
            ):
                kind = "age"
        out.append(Number(tokens[start].start(), tokens[j - 1].end(), kind, n, unit))
        i = j
    return out


def stated_age(text):
    ages = {x.value for x in scan(text) if x.kind == "age"}
    if len(ages) > 1:
        raise ValueError("age")
    if ages:
        age = ages.pop()
        if age != int(age) or not 0 <= age <= 130:
            raise ValueError("age")
        return int(age)


def relative(text):
    """Only an explicit direction licenses an offset."""
    less = bool(LESS.search(text.lower()))
    more = bool(MORE.search(text.lower()))
    if less and more:
        raise ValueError("direction")
    return -1 if less else int(more)


def integer(n):
    if n != int(n):
        raise ValueError("fraction")
    return int(n)


class Unreadable(ValueError):
    """A literal span exists but the local grammar cannot establish a value."""


def periods(values, text):
    """Partition an ordered comparison into terms before selecting a member."""
    groups = []
    rank = {"year": 3, "month": 2, "day": 1}
    for v in values:
        prior = groups[-1][-1] if groups else None
        if (
            not prior
            or rank[prior.unit] <= rank[v.unit]
            or not re.fullmatch(
                r"\s*(?:and|plus|aur|और|जोड़कर|minus|less|[+,-])?\s*",
                text[prior.end : v.start],
                re.IGNORECASE,
            )
        ):
            groups.append([])
        groups[-1].append(v)
    return groups


def bind(key, text, evidence, old=None, position=None, count=1, add=False):
    spans = [m.span() for m in re.finditer(re.escape(evidence), text, re.IGNORECASE)]
    values = [
        v
        for v in scan(text)
        if v.kind == key or v.kind == "scalar" and key in ("amount", "quantity", "age")
    ]
    typed = [v for v in values if v.kind == key]
    if typed:
        values = typed
    candidates = [
        v for v in values if any(a <= v.start and v.end <= b for a, b in spans)
    ]
    if not candidates:
        raise Unreadable("incomplete")
    if key == "tenure":
        groups = periods(values, text)
        if position is not None and len(groups) == count and count > 1:
            selected = groups[position]
            if not any(v in candidates for v in selected):
                raise ValueError("order")
            candidates = selected
        elif len(periods(candidates, text)) > 1:
            raise ValueError("ambiguous")
    elif position is not None and len(values) == count and count > 1:
        if values[position] not in candidates:
            raise ValueError("order")
        candidates = [values[position]]
    direction = 0
    if key in ("tenure", "amount", "quantity"):
        # Do not treat "more" or "plus" on another comparison member
        # as an instruction to change this member's prior value.
        direction = relative(evidence if count > 1 and not add else text)
    if add:
        if old is None:
            raise ValueError("base")
        if not direction:
            raise Unreadable("offset")
    if key == "tenure":
        from dialogue.queries import Term

        if len({v.unit for v in candidates}) != len(candidates):
            raise ValueError("ambiguous")
        months = days = 0
        for i, v in enumerate(candidates):
            sign = (
                direction
                if direction and (len(candidates) == 1 and old is not None or i)
                else 1
            )
            if v.unit == "day":
                days += sign * integer(v.value)
            else:
                months += sign * integer(v.value * (12 if v.unit == "year" else 1))
        if direction and len(candidates) == 1 and isinstance(old, Term):
            months += old.months
            days += old.days
        term = Term(months, days)
        if not 0 < term.key() <= 100000:
            raise ValueError("term")
        return term
    if (
        len(candidates) == 2
        and key == "amount"
        and direction
        and re.search(r"\b(?:by|se|plus|minus)\b|से|\+", evidence, re.IGNORECASE)
    ):
        return integer(candidates[0].value + direction * candidates[1].value)
    if len(candidates) != 1:
        raise ValueError("ambiguous")
    v = candidates[0].value
    if key == "percentage":
        return v
    if direction and (add or len(values) == 1 and old is not None):
        if type(old) != int:
            raise ValueError("base")
        return old + direction * integer(v)
    return integer(v)
