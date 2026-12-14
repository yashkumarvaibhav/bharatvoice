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
