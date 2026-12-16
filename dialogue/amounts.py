"""Money cues are distinct from account endings and never perform arithmetic on balances."""

import re

DIGITS = {
    w: str(i)
    for wds in (
        "zero one two three four five six seven eight nine",
        "शून्य एक दो तीन चार पाँच छह सात आठ नौ",
        "shunya ek do teen chaar paanch chhe saat aath nau",
    )
    for i, w in enumerate(wds.split())
}
DIGITS["पांच"] = "5"
DIGIT = "(?:" + "|".join(DIGITS) + ")"
VALUES = {
    **DIGITS,
    "dedh": "1.5",
    "डेढ़": "1.5",
    "sawa": "1.25",
    "सवा": "1.25",
    "fifty": "50",
    "pachaas": "50",
    "पचास": "50",
}
STRICT = re.compile(
    r"above|more than|greater than|over\b|से (?:ज़?्यादा|अधिक)|se (?:upar|zyada)"
)
WEEK = re.compile(
    r"(?:last|past|पिछले|pichhle|pichle)\s*(?:7|seven|सात|saat)\s*(?:days?|दिन|din)"
)
HISTORY = re.compile(r"transaction|लेनदेन|ट्रां|ट्रान")


def scoped_digits(text):
    def restore(m):
        return m[1] + "".join(DIGITS[w] for w in m[2].split())

    # Never consume a prefix of a longer digit run.
    return re.sub(
        rf"(rupees? |₹\s*)({DIGIT}(?: +{DIGIT}){{3}})(?![ ,.-]*(?:{DIGIT}|\d))",
        restore,
        text,
    )


def mention(q):
    amounts = []
    for value, scale in re.findall(
        r"(?<!\w)([0-9]+|"
        + "|".join(VALUES)
        + r")\s*(lakh|lac|लाख|हज़?ार|thousand|hazaar)",
        q,
    ):
        amounts.append(
            int(
                float(VALUES.get(value, value))
                * (100000 if scale in ("lakh", "lac", "लाख") else 1000)
            )
        )
    if not amounts:
        amounts = [
            int(v.replace(",", ""))
            for v in re.findall(
                r"(?<![\d.,])(?:[0-9]{1,2},[0-9]{3}|[0-9]{3,4})(?!\d|[.,]\d)", q
            )
        ]
    if len(amounts) == 1 and 0 < amounts[0] < 100000000:
        if HISTORY.search(q) and STRICT.search(q):
            return "filter", amounts[0]
        if re.search(r"\bfd\b|एफडी|deposit|invest|earn|ब्याज|return", q):
            return "calculation_input", amounts[0]
        if re.search(r"₹|rupee|रुप|paid|pay|salary|कटे|lakh|हज़?ार|hazaar|thousand", q):
            return "context", amounts[0]
    return None


# Currency syntax only. Never parse caller intent or choose a tariff here.
_MONEY = r"(?:[1-9]\d{0,2}(?:,\d{3}){1,2}|[1-9]\d?(?:,\d{2}){1,2},\d{3}|[1-9]\d{3,6})"
_CURRENCY = r"(?:usd|cad|eur|gbp|inr|rs\.?|dollars?|euros?|pounds?|rupees?|us dollars?|अमेरिकी डॉलर|डॉलर|रुपए|रुपये|यूरो|पाउंड)"
_PUBLIC_AMOUNT = re.compile(
    rf"(?<![\w.,])(?:(?P<prefix>[$£€₹]|{_CURRENCY})\s*(?P<value>{_MONEY})|(?P<suffix_value>{_MONEY})\s*(?P<suffix>{_CURRENCY}))(?!\w|[.,]\d|[ -]+\d)"
)


def public_currencies(text):
    """Split explicitly denominated principals into short scale groups."""

    def scaled(raw):
        n = int(raw.replace(",", ""))
        if n >= 100_000_000:
            return raw
        words = []
        for scale, name in (
            (10_000_000, "crore"),
            (100_000, "lakh"),
            (1000, "thousand"),
            (100, "hundred"),
            (1, ""),
        ):
            part, n = divmod(n, scale)
            if part:
                words.append(f"{part} {name}".strip())
        return " ".join(words)

    def units(match):
        value = scaled(match["value"] or match["suffix_value"])
        if match["prefix"]:
            unit = match["prefix"]
            return unit + ("" if unit in "$€£₹" else " ") + value
        return value + " " + match["suffix"]

    normalized = _PUBLIC_AMOUNT.sub(units, text)
    # A separately stated denomination can modify a grouped principal.
    # Never exempt an unmarked, ungrouped sequence or normalize a second
    # number on the strength of the first number's currency sign.
    if (
        normalized == text
        and re.search(r"\b(?:usd|eur|gbp|cad|inr)\b|डॉलर", text)
        and re.search(r"\b(?:fcnr|fd|deposit)\b|जमा|एफसीएनआर", text)
    ):
        normalized = re.sub(
            r"(?<![\w.,])\d{1,3},\d{3}(?![\w,]|[.]\d)", lambda m: scaled(m[0]), text
        )
    return normalized
