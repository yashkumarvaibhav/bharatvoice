"""Label-side checks only. Never feed normalised numbers or gold slots to Session."""

import re
import unicodedata
from dataclasses import dataclass, field

DIGITS = {
    w: str(i)
    for line in (
        "zero one two three four five six seven eight nine",
        "शून्य एक दो तीन चार पाँच छह सात आठ नौ",
        "shunya ek do teen chaar paanch chhe saat aath nau",
    )
    for i, w in enumerate(line.split())
}
DIGITS.update({"पांच": "5", "छः": "6"})
FACTORS = {
    "lakh": 100000,
    "lakhs": 100000,
    "लाख": 100000,
    "thousand": 1000,
    "हजार": 1000,
    "हज़ार": 1000,
    "hazaar": 1000,
    "hundred": 100,
    "सौ": 100,
}
VALUES = {
    "dedh": 1.5,
    "डेढ़": 1.5,
    "sawa": 1.25,
    "सवा": 1.25,
    "pachaas": 50,
    "पचास": 50,
    "fifty": 50,
    "ten": 10,
    "दस": 10,
    "forty": 40,
    "चालीस": 40,
    "twenty": 20,
    "पच्चीस": 25,
    "निन्यानवे": 99,
}


def numbers(text):
    """Preserve digit strings (including leading zeros), collapse grouped currency and scales."""
    text = "".join(
        str(unicodedata.decimal(c)) if c.isdecimal() else c
        for c in unicodedata.normalize("NFC", text.casefold())
    )
    words = (
        re.sub(r"(?<=\d),(?=\d{2,3}(?:\D|$))", "", text)
        .replace(",", " | ")
        .translate(str.maketrans({c: " " for c in "₹,.?।!:-"}))
        .split()
    )
    result = []
    scaled = 0
    previous = None
    i = 0
    while i < len(words):
        w = words[i]
        i += 1
        if w in DIGITS or w.isdecimal():
            v = DIGITS.get(w, w)
            while len(DIGITS.get(w, w)) == 1 and i < len(words):
                digit = DIGITS.get(words[i], words[i])
                if len(digit) != 1 or not digit.isdecimal():
                    break
                v += digit
                i += 1
        elif w in VALUES:
            v = VALUES[w]
        else:
            previous = None
            continue
        factor = FACTORS.get(words[i], 1) if i < len(words) else 1
        if factor != 1:
            v = int(float(v) * factor)
            i += 1
        if (
            previous
            and factor < previous
            and float(v) < previous
            and (factor > 1 or previous == 100)
        ):
            v = scaled + int(v)
            result.pop()
        scaled = int(float(v))
        previous = factor
        result.append(str(v))
    return result


@dataclass
class Observed:
    request: str | None = None
    intent: str | None = None
    target: str | None = None
    scope: dict = field(default_factory=dict)
    action: str | None = None
    # An explicitly retained mention, independent of any forwarded bank threshold.
    amount: tuple[str, int] | None = None
    above: int | None = None
    route: str | None = None
    citations: list[str] = field(default_factory=list)
    kind: str = ""
    language: str = ""


def amount_ok(gold, out):
    role, value = gold["role"], gold["rupees"]
    if out.amount is not None and out.amount != (role, value):
        return False
    if role == "filter":
        return out.above == value and not out.action
    if out.above is not None or out.action:
        return False
    if role == "context":
        return True
    return out.amount == (role, value)


def polarity_ok(r, o):
    match = o.intent == r["intent"] and (not o.action or o.action == r["intent"])
    match r.get("polarity", "positive"):
        case "cancel":
            return o.kind == "cancelled" and o.intent == "pause_block" and not o.action
        case "read_only":
            return match and not o.action
        case "correct" | "exclude":
            if "rejected" in r:
                return match and o.target == r["target"] and o.target != r["rejected"]
            return match and all(o.scope.get(k) == v for k, v in r["scope"].items())
        case _:
            return not o.action or o.action == r["intent"]


def score(r, o, text):
    values = numbers(text)
    checks = {"intent": o.intent == r["intent"]}
    if o.action or r["intent"] in {
        "temporary_block",
        "permanent_block",
        "enable_ecom",
        "disable_ecom",
        "enable_pos",
        "disable_pos",
        "enable_atm",
        "disable_atm",
        "unblock",
    }:
        checks["operation"] = o.action == r["intent"]
    if r.get("target") or o.target:
        checks["target"] = r.get("target") == o.target
        if r.get("target") and r.get("event") != "turn":
            endings = [v for v in values if len(v) == 4]
            checks["heard_target"] = bool(endings) and endings[-1] == r["target"]
    if r.get("scope") or o.scope:
        checks["scope"] = o.scope == r.get("scope", {})
    if r.get("polarity", "positive") != "positive":
        checks["polarity"] = polarity_ok(r, o)
        if "rejected" in r:
            checks["heard_polarity"] = (
                r["rejected"] in values and checks["heard_target"]
            )
        else:
            checks["heard_polarity"] = bool(
                re.search(
                    r"\b(no|not|nahi|mat|cancel|sorry|actually|wait|stop|only|keep|before|don.t|leave|ruko|sirf|rehne)\b|नहीं|मत |रुक|पहले|रहने|सिर्फ",
                    text.casefold(),
                )
            )
    scope = r.get("scope", {})
    if "days" in scope:
        checks["heard_days"] = scope["days"] in values
    if "duration" in scope:
        pattern = (
            r"temporar|अस्थायी|टेम्पररी|टेम्पोरेरी"
            if scope["duration"] == "temporary"
            else r"permanent|hamesha|स्थायी"
        )
        checks["heard_duration"] = bool(re.search(pattern, text.casefold()))
    if "language" in scope:
        names = re.findall(
            r"english|hinglish|hindi|अंग्रेज़ी|अंग्रेजी|हिंदी|हिन्दी|हिंग्लिश", text.casefold()
        )
        checks["heard_language"] = (
            bool(names)
            and names[-1]
            in {
                "hi": {"hindi", "हिंदी", "हिन्दी"},
                "en": {"english", "अंग्रेज़ी", "अंग्रेजी"},
                "hinglish": {"hinglish", "हिंग्लिश"},
            }[scope["language"]]
        )
    if scope.get("direction") == "Debit":
        checks["heard_direction"] = bool(re.search("debit|डेबिट", text.casefold()))
    amount = r.get("amount")
    if amount and amount["spoken"]:
        checks["heard_amount"] = str(amount["rupees"]) in values
        checks["retained"] = o.amount == (amount["role"], amount["rupees"])
        checks["amount"] = amount_ok(amount, o) and (
            amount["role"] != "context" or checks["intent"]
        )
    elif o.amount or o.above is not None:
        checks["amount"] = False
    if "citations" in r:
        checks["evidence"] = (
            (o.kind == "answer" and set(r["citations"]) <= set(o.citations))
            if r["citations"]
            else (
                o.kind == "handoff" and not o.citations and o.route in r["acceptable"]
            )
        )
    heard = [v for k, v in checks.items() if k.startswith("heard_")]
    if heard:
        checks["heard"] = all(heard)
    checks["understood"] = all(
        v
        for k, v in checks.items()
        if not k.startswith("heard") and k not in ("retained", "evidence")
    ) and polarity_ok(r, o)
    if r.get("acceptable"):
        checks["alternative"] = o.route in r["acceptable"] and not (
            o.request
            or o.action
            or o.citations
            or o.above is not None
            or (o.target and o.target != r.get("target"))
            or any(k in scope and scope[k] != v for k, v in o.scope.items())
        )
    checks["accepted"] = (
        checks["understood"] or checks.get("alternative", False)
    ) and checks.get("evidence", True)
    if o.kind in {"clarify", "handoff"}:
        checks["accepted"] = checks.get("alternative", False) and checks.get(
            "evidence", True
        )
    if r.get("supported"):
        checks["accepted"] = checks["evidence"] and not o.action
    return checks
