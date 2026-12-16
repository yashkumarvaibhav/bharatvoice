"""Classify normalized caller quantities before updating any monetary slot."""

import re
from dataclasses import dataclass

from kb.rate_slots import amount

MONEY = re.compile(
    r"(?:₹\s*|rs\.? |inr )?\d+(?:\.\d+)?\s*(?:crore|lakh|thousand|hundred)(?:\s+(?:and |aur |और )?\d+(?: (?:thousand|hundred))?(?![\d.]| (?:month|year|day|lakh|crore)))*"
    r"|(?:₹\s*|rs\.? |inr )\d+(?:\.\d+)?|\d+(?:\.\d+)? (?:rupees?|rupaye|रुपये|रुपए)"
)
NUMBER = re.compile(MONEY.pattern + r"|\d+(?:\.\d+)?")
FEE = r"(?:fees?|charges?|cost|penalty|commission|tax|शुल्क|फीस|चार्ज|कटौती)"
PAST = re.compile(
    r"\b(?:said|quoted|mentioned|told me|earlier|bola|bataya|pehle)\b|बताय[ाेी]|कहा|पहले"
)
DEDUCT = re.compile(
    r"\b(?:deduct\w*|charged|cut|debit(?:ed)?|kat(?:e\w*|ta|na)|kateg\w*|lagenge|lagega)\b|कट[ेैता]|काट(?:ेंगे|ेगा|ेगी)|लगे|वसूल"
)
PRINCIPAL = r"(?:send(?:ing)?|receiv(?:e|ing)|deposit(?:ing)?|invest(?:ing)?|transfer(?:ring)?|principal|amount|balance|rakam|bhej\w*|jama|रकम|राशि|जमा|भेज[ऀ-ॣ]*)"
PRODUCT = r"(?:fd|rd|fcnr|imps|neft|rtgs|outward|inward|loan|investment|payment|एफडी)"
COUNT = re.compile(
    r"(?:duplicate |physical |successful |डुप्लिकेट )*(?:transactions?|statements?|payments?|redemptions?|visits?|times|copies|cards?|बार|लेनदेन|स्टेटमेंट)"
)


@dataclass(frozen=True)
class Number:
    role: str
    value: int | None
    start: int


def classify(text, age=None, quoted=()):
    """Use adjacent words, not the size of a number, to identify its role."""
    # Keep the second amount separate when it introduces a charge or count,
    # while preserving compound amounts such as two lakh and ten thousand.
    text = re.sub(
        r"(?<=\w) (?:and|aur|और) (?=\d+ (?:rupees?|fees?|charges?|transactions?|statements?|बार|शुल्क))",
        lambda m: "," + " " * (len(m[0]) - 1),
        text,
    )
    for m in NUMBER.finditer(text):
        left = text[: m.start()].rstrip()
        right = text[m.end() :].lstrip()
        token = m[0]
        numeric = re.search(r"\d+(?:\.\d+)?", token)[0]
        value = int(numeric) if numeric.isdigit() else None
        money = MONEY.fullmatch(token)
        if money:
            try:
                value = amount(token)
            except ValueError:
                value = None
        local_left = re.split(r"[,?;।]|\d", left)[-1].strip()
        local_right = re.split(r"[,?;।]|\d", right)[0].strip()
        if not money and re.match(r"%|percent|प्रतिशत|pratishat", right):
            role = "rate"
        elif (
            not money
            and age is not None
            and value == age
            and not re.match("month|day", right)
        ):
            role = "age"
        elif not money and re.match(r"(?:month|year|day)\b", right):
            role = "tenure"
        elif not money and COUNT.match(right):
            role = "quantity"
        elif re.search(rf"{FEE} (?:is |of |was )?$", left + " ") or re.match(
            rf"(?:(?:is|was) (?:the |your )?)?{FEE}(?![\wऀ-ॣ])", right
        ):
            role = "quoted" if PAST.search(local_left) or value in quoted else "fee"
        elif re.search(
            rf"(?<![\wऀ-ॣ]){PRINCIPAL}(?: is| of| to| only| is only| now)?$", left
        ) or re.match(rf"{PRINCIPAL}(?![\wऀ-ॣ])", right):
            role = "principal"
        elif (
            PAST.search(local_left)
            or value in quoted
            and not re.search(r"\b(?:on|for|now|instead|change to)$", left)
        ):
            role = "quoted"
        elif DEDUCT.search(local_left + " " + local_right):
            role = "fee"
        elif re.search(rf"\b{PRODUCT}$", left) or re.match(rf"{PRODUCT}\b", right):
            role = "principal"
        elif (
            money
            and (
                re.search(r"\b(?:crore|lakh|thousand|hundred)\b", token)
                or re.search(
                    r"\b(?:on|for|now|actually|only|make it|change to|instead|add|subtract|plus|minus|ab|if|of|than|and|aur)$|अब$|और$",
                    left,
                )
                or re.match(
                    r"meet|qualif|enough|more|less|कम|और|aur|kam|zyada|कर|instead|पर|pe\b|par\b",
                    right,
                )
                or not left
                and not right.strip("?.!। ")
            )
            or not money
            and re.match(r"(?:more|less|कम|ज़्यादा)(?! (?:day|year|month))", right)
        ):
            role = "proposed"
        else:
            role = "unassigned" if money else "quantity"
        yield Number(role, value, m.start())
