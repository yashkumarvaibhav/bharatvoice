"""Keyword candidates only. A caller still needs product, terms and eligibility checks."""

import json
import re
from functools import cache
from pathlib import Path

from kb.phrasing import normalise


def tokens(text):
    return {
        w.rstrip("s")
        for w in re.findall("[a-z0-9]+", text.lower())
        if len(w) > 2 or w == "fd"
    }


@cache
def index():
    path = Path(__file__).resolve().parents[1] / "data/kb/passages.jsonl"
    for_index = []
    for line in path.read_text().splitlines():
        p = json.loads(line)
        for_index.append((p, tokens(p["text"]), tokens(" ".join(p["section"]))))
    return for_index


DATE = "2026-04-23"
NUMBERS = dict(
    zip(
        [
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
        ],
        range(1, 13),
    )
)
NUMBERS.update(ek=1, do=2, teen=3, chhe=6, barah=12, एक=1, दो=2, तीन=3, छह=6, बारह=12)
TERM = re.compile(
    r"(?<![\w.])(\d{1,3}|"
    + "|".join(NUMBERS)
    + r")[ -]*(years?|yrs?|saal|साल|वर्ष|months?|mos?|mahine|महीने|माह)(?!\w)",
    re.IGNORECASE,
)


def months(text):
    text = normalise(text)
    matches = TERM.findall(text)
    if len(matches) != 1 or re.search(
        r"days?|दिन|half|आधा|\d[.,]\d+\s*(?:years?|months?)", text.lower()
    ):
        return None
    n, unit = matches[0]
    return (int(n) if n.isdigit() else NUMBERS[n]) * (
        12 if unit.startswith(("y", "saal", "साल", "वर्ष")) else 1
    )


def slab_id(term, residence):
    if not term or not 1 <= term <= 120 or residence == "nre" and term < 12:
        return None
    # Whole-month endpoints of the retail table. NRE starts at exactly 12 months.
    offset = next(
        i
        for i, end in enumerate((1, 3, 6, 12, 15, 18, 24, 30, 36, 45, 59, 120))
        if term <= end
    )
    if residence == "nre":
        return f"rates-3-0-{offset}"
    return f"rates-2-0-{(23 if residence == 'nro' else 6) + offset}"


def topic(query):
    q = query.lower()

    def has(pattern):
        return re.search(pattern, q)

    if has("credit card") and has(
        "late payment|late fee|late credit card payment|payment late|देरी|देर से"
    ):
        return "late"
    if has(r"personal loan|पर्सनल लोन|व्यक्तिगत ऋण"):
        return "loan"
    if has(r"lounge|लाउंज"):
        return "lounge"
    if has(r"card|कार्ड") and has(
        "shopping|shop online|online purchase|cashback|e-commerce|खरीदारी"
    ):
        return "shopping"
    if has(r"\bfd\b|deposit|एफडी|सावधि जमा"):
        if has("saving|बचत") and has(
            r"different|compare|versus|अंतर|फर्क|vs|better|choose|between|या|\bor\b|\bya\b"
        ):
            return "compare"
        if has(
            r"overdraft|borrow|against|without breaking|बिना तोड़े|तोड़े बिना|bina tode|tode bina"
        ):
            return "liquidity"
        if has(
            "premature|penalt|early|जुर्माना|closure|break|तोड़|todna|todun|close.*before"
        ):
            return "penalty"
        if has("flexib|overdraft|against|liquid|before maturity|पहले"):
            return "liquidity"
        return "fd"
    if has(r"account|खात|savings|balance"):
        if has(r"salary|वेतन") and has("suit|fit|recommend|सही"):
            return "salary"
        if has(r"zero|digital|cannot maintain|नहीं कर|बिना|no minimum|शून्य"):
            return "zero"
        if has("minimum|न्यूनतम|amb|maintain|average|औसत"):
            return "minimum"
        if has("benefit|फायदे"):
            return "benefits"
    if has("profile|everyone|प्रोफाइल"):
        return "profile"
    return None


def search(query, limit=5):
    q = query.lower()
    kind = topic(q)
    if kind in {"shopping", "profile"}:
        return []
    words = tokens(q) - {
        "what",
        "how",
        "the",
        "for",
        "can",
        "get",
        "are",
        "tell",
        "and",
        "account",
        "which",
        "this",
        "with",
    }
    term = months(q)
    residence = "nre" if "nre" in q else "nro" if "nro" in q else "domestic"
    target = slab_id(term, residence)
    if kind == "fd" and TERM.search(q) and not target:
        return []

    def score(row):
        p, body, title = row
        text = p["text"].lower()
        dated = p["effective_date"] == DATE
        if kind == "fd":
            if dated and p["id"] == target:
                return 100
            return (
                20
                if "fixed deposit (fd)" in " ".join(p["section"]).lower()
                and text.startswith(("minimum deposit", "flexible tenure"))
                else 0
            )
        if kind == "late":
            return 100 if dated and text.startswith("late payment charges |") else 0
        if kind == "loan":
            return 100 if dated and "| personal loan |" in text else 0
        if kind == "penalty":
            return (
                50
                if "term deposits" in p["section"][0].lower() and "penalt" in text
                else 0
            )
        if kind == "liquidity":
            return (
                30 + int("funds" in text)
                if "overdraft" in title and ("fd" in body or "utilized" in body)
                else 0
            )
        if kind == "compare":
            return (
                30
                if text.startswith(
                    (
                        "flexible tenure from",
                        "international atm withdrawal facility",
                        "premature withdrawal penalties",
                    )
                )
                else 0
            )
        if kind == "lounge":
            if "royale" in title and "lounge" in body:
                return 51 + int("requires" in text)
            return 50.5 if dated and text.startswith("au royale debit card |") else 0
        if kind in {"zero", "salary"}:
            if dated and "digital savings account" in text:
                return 40
            return 50 if "digital" in title and "zero balance savings" in text else 0
        if kind == "minimum":
            if (
                dated
                and "domestic savings account" in p["section"][0].lower()
                and "savings account" in text
            ):
                return (
                    20
                    + 3 * len(words & tokens(text.split("|")[0]))
                    + int("nil" in body)
                )
            return 0
        if kind == "benefits":
            return (
                20 + len(words & title)
                if "saving" in title and "benefit" in title and "lounge" in body
                else 0
            )
        hits = words & (body | title)
        if not hits:
            return 0
        points = 3 * len(hits) + len(words & body)
        if dated and words & {"rate", "fee", "charge", "balance", "interest"}:
            points += 3
        if dated and "processing" in words & title and "%" in text:
            points += 8
        return points

    ranked = sorted(
        ((score(row), row[0]) for row in index()), key=lambda pair: -pair[0]
    )
    return [p for s, p in ranked[:limit] if s]
