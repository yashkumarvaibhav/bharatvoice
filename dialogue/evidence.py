"""D-062. Check individual claim spans, including the selected FD column."""

import re

from dialogue.binding import bind
from dialogue.conditions import (
    CARDS,
    DANGER,
    LOANS,
    SAVINGS,
    numbers,
    relation,
    tags,
)
from dialogue.grounding import Rejected
from kb.facets import age, covers, money, numeric, slab, tenures
from kb.retrieve import canonical, terms

NON = re.compile(r"(?:non|नॉन|गैर)[ -]*callable")
LANG = {
    "en": "English only",
    "hi": "Hindi in Devanagari",
    "hinglish": "Hinglish in Roman script",
}
ROMAN = re.compile(
    r"\b(?:hai|hain|ka|ki|ke|mein|liye|se|aur|par|tak|ko|milta|hoga|hoti|hota|kya|sakte|chahiye|nahi|lagta|karein|milti|milte|honge|hogi|hote|lagti|lagte|chahiye|zaroori|sakta|sakti|kijiye|karen|padta|padti|hamesha|shulk|rupaye|mahine|saal|seva|nahiin)\b",
    re.IGNORECASE,
)


BANKING_NOUNS = frozenset(
    [
        "balance",
        "account",
        "accounts",
        "savings",
        "current",
        "card",
        "cards",
        "debit",
        "credit",
        "emi",
        "emis",
        "fd",
        "fds",
        "rd",
        "rate",
        "loan",
        "loans",
        "upi",
        "neft",
        "imps",
        "rtgs",
        "atm",
        "kyc",
        "cheque",
        "pin",
        "otp",
        "interest",
        "statement",
        "branch",
        "bank",
        "salary",
        "deposit",
        "deposits",
        "payment",
        "payments",
        "transaction",
        "transactions",
        "fee",
        "charge",
        "charges",
    ]
)


def turn_language(q, selected):
    """Keep neutral labels in the selected language. Switch requests are handled by Session."""
    q = q.casefold()
    roman = ROMAN.search(q) or re.search(
        r"\b(?:batao|bataiye|kitn[aei]|kaise|mujhe|mera|meri|mere)\b", q
    )
    english = re.search(r"\b(?:what|how|when|where|which|could you|tell me|can i)\b", q)
    if re.search("[अ-ह]", q):
        words = re.findall("[a-z]+", q)
        if not (
            roman
            or english
            or re.search(r"क्या|कितन|कौन|बताइ|बताएं|कैसे|मुझे|चाहिए|है", q)
            or (
                words
                and re.search(r"कब|बताओ|करो|करना|दीजिए|कीजिए|\b(?:block|freeze)\b", q)
            )
        ):
            return selected
        if words and (
            selected == "hinglish"
            or roman
            or any(word not in BANKING_NOUNS for word in words)
        ):
            return "hinglish"
        return "hi"
    if roman:
        return "hinglish"
    if english:
        return "en"
    return selected


def language_ok(text, lang):
    hindi = bool(re.search("[अ-ह]", text))
    if lang == "hi":
        return hindi and not re.search(
            r"\b(?:is|are|you|your|the|will|can|has|have)\b", text, re.IGNORECASE
        )
    return not hindi and bool(ROMAN.search(text)) == (lang == "hinglish")


def senior(q):
    m = re.search(
        r"(?:dad|father|mother|mom|papa|mummy|पापा|पिता|माँ|माता)\s*(?:is |are |ki |की )?(\d{2,3})\b",
        numeric(q),
    )
    return "senior" in terms(q) or (age(q) or (int(m[1]) if m else 0)) >= 60


def check_fd(q, p, quote, text):
    keys = terms(q)
    residence = keys & {"nre", "nro"} or {"domestic"}
    category = "senior" if senior(q) else "regular"
    mode = bool(NON.search(canonical(q)))
    stated = terms(text)
    if (
        {"regular", "senior"} <= keys
        and (
            "compare" in keys
            or re.search(
                r"\b(?:versus|vs|difference|both|dono|farak)\b|तुलना|दोनों|अंतर", q
            )
        )
        and age(q) is None
    ):
        # A comparison needs one explicitly labelled rate per claim. The
        # corresponding column, tenure, mode and amounts still must match.
        labels = stated & {"regular", "senior"}
        if len(labels) != 1 or mode or residence != {"domestic"}:
            raise Rejected("comparison")
        category = labels.pop()
    if (
        not residence <= terms(p["section"][0])
        or category == "senior"
        and (mode or residence != {"domestic"})
    ):
        raise Rejected("category")
    if (
        stated & {"regular", "senior"} - {category}
        or stated & {"domestic", "nre", "nro"} - residence
        or "callable" in stated
        and bool(NON.search(canonical(text))) != mode
    ):
        raise Rejected("scope")
    amounts = money(q)
    if (
        any(n >= 30000000 or mode and n < 10001000 for n in amounts)
        or mode
        and not amounts
    ):
        raise Rejected("amount")
    if not any(covers(p, t) for t in tenures(q)):
        raise Rejected("tenure")
    cols = p["text"].split("|")
    col = -1 if mode else 2 if category == "senior" else 1
    rates = {v for v, u, _ in numbers(text) if u == "%"}
    if (
        not rates
        or col >= len(cols)
        or rates != {v for v, u, _ in numbers(cols[col]) if u == "%"}
    ):
        raise Rejected("column")
    return " ".join(
        [*sorted(residence), "non-callable" if mode else "callable", category]
    )


def check(q, p, quote, text, *, composite=False):
    if (
        not quote.strip()
        or quote not in p["text"]
        or not text.strip()
        or DANGER.search(text)
    ):
        raise Rejected("span")
    if re.search(
        r"not (?:available|provided|listed|specified)|unavailable|not in (?:the )?kb|जानकारी नहीं|उपलब्ध नहीं|available nahi",
        text,
        re.IGNORECASE,
    ) and not re.search(r"unavailable|not available", quote, re.IGNORECASE):
        raise Rejected("missing evidence")
    relation(text, quote)
    for date in re.findall(
        r"\b(?:\d{1,2}\s+)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[ ,]+\d{2,4}\b",
        text.casefold(),
    ):
        if date not in quote.casefold():
            raise Rejected("date")
    if re.search(r"₹(?!\s*\d)|(?<!\d)%(?!\d)", re.sub(r"\s+%", "%", text)):
        raise Rejected("unit")
    if re.search(r"(?:₹|%)(?!\s*\d)", text) and not re.search(r"\d", text):
        raise Rejected("unit")
    if re.search(
        r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twenty|fifty|hundred)\s+(?:lakh|crore|percent|rupees|months?|years?|days?)",
        text,
        re.IGNORECASE,
    ):
        raise Rejected("use digits")
    for d in re.findall(r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}", canonical(text)):
        if d not in canonical(quote):
            raise Rejected("date")
    if not composite:
        # A prose waiver or an unrelated bare table index is not a quoted amount.
        amounts = {v for v, u, _ in numbers(quote) if u == "money"}
        for cell in quote.split("|")[1:]:
            if "fee" in terms(cell):
                amounts.update(v for v, u, _ in numbers(cell) if not u)
        if any(u == "money" and v not in amounts for v, u, _ in numbers(text)):
            raise Rejected("quantity")
        bind(q, p, quote, text)
    requested = tags(q)
    source = terms(" ".join([*p["section"], quote]))
    for dimension in (CARDS, SAVINGS, LOANS, {"nre", "nro"}, {"debit", "credit"}):
        if requested & dimension and not requested & dimension & source:
            raise Rejected("variant")
    if not slab(p):
        if (
            requested & {"domestic", "nre", "nro"}
            and source & {"domestic", "nre", "nro"}
            and not requested & source & {"domestic", "nre", "nro"}
        ):
            raise Rejected("residency")
        if "fd" in requested and any(u == "%" for _, u, _ in numbers(text)):
            if (
                "senior" in source
                and not senior(q)
                or senior(q)
                and "regular" in source
                and "senior" not in source
            ):
                raise Rejected("category")
            if "callable" in source and bool(NON.search(canonical(q))) != bool(
                NON.search(canonical(quote + " " + " ".join(p["section"])))
            ):
                raise Rejected("callability")
    if slab(p):
        return check_fd(q, p, quote, text)
    return ""
