"""Arithmetic over SIMULATED published tariffs. Never use a writer-supplied price."""

import re
from decimal import Decimal

from dialogue.quantities import number_words
from dialogue.row_speech import choose, values
from dialogue.tariffs import number
from kb.rate_slots import digits

LOW = re.compile(
    r"\b(?:cheap(?:er|est)|low(?:er|est)|least expensive|sast[ai]|kam charge)\b|सस्त[ाीे]|सबसे कम",
    re.IGNORECASE,
)
HIGH = re.compile(
    r"\b(?:highest|higher|costlier|most expensive|mehnga)\b|सबसे ज़्यादा|महँगा",
    re.IGNORECASE,
)
SUM = re.compile(r"\b(?:total|sum|combined|together|jod|kul)\b|कुल|जोड़", re.IGNORECASE)
DIFF = re.compile(
    r"\b(?:difference|gap|percentage points?|(?:how many|kitne) points?|points? (?:less|more|kam|zyada)|how much (?:more|less)|farak|fark)\b|अंतर|फर्क|फ़र्क|प्रतिशत अंक|पॉइंट|पॉइंट्स|कितने अंक",
    re.IGNORECASE,
)


def requested(q):
    if SUM.search(q):
        return "sum"
    if LOW.search(q):
        return "lowest"
    if HIGH.search(q):
        return "highest"
    if DIFF.search(q):
        return "difference"
    return ""


def basis(r):
    text = r["display_text"].lower()
    if (
        r["unit"] not in ("INR", "%")
        or r["value"] is None
        or re.search(
            r"whichever|minimum|subject to|maximum|\bor\b|customizable|conditional|incremental",
            text,
        )
    ):
        return None
    period = r["conditions"].get("period")
    for name, pattern in [
        ("month", r"per month|monthly|\bamb\b"),
        ("quarter", r"quarter|\baqb\b"),
        ("year", r"annual|per annum|p\.\s*a\."),
        ("transaction", r"per transaction|/\s*transaction"),
    ]:
        if re.search(pattern, text + " " + r["attribute"]):
            period = name
            break
    if r["product"] == "transfer":
        period = "transaction"
    tax = (
        "inclusive"
        if "inclusive" in text
        else "GST"
        if "gst" in text
        else "applicable taxes"
        if "tax" in text
        else ""
    )
    return (
        "%" if r["attribute"] == "markup" and r["value"] == 0 else r["unit"],
        r["conditions"].get("currency", "INR"),
        period,
        tax,
        bool(re.search("up ?to", text)),
        r["attribute"],
    )


def quantity(r, q):
    """Count only published units, independently of how often the writer cited them."""
    text = r["display_text"].lower()
    for noun, forms in [
        ("statement", "statements?|copies|कॉपी|प्रतियाँ|स्टेटमेंट|विवरण"),
        (
            "transaction",
            "transactions?|purchases?|kharid(?:ari)?|खरीद(?:ारी)?|times|baar|बार|लेनदेन",
        ),
        ("redemption", "redemptions?|रिडेम्प्शन|times|baar|बार"),
        ("cheque", "cheques?|चेक"),
    ]:
        if not re.search(
            r"(?:per |/\s*)(?:successful |duplicated physical )?" + noun + r"\b", text
        ) and not (noun == "transaction" and r["product"] == "transfer"):
            continue
        matches = re.findall(
            r"(?<![₹\d])\b(\d{1,3}) (?:(?:successful|reward|physical|credit card|क्रेडिट कार्ड|duplicate[ds]?|paper|old|previous|purane|purani|पुराने|पुरानी|extra|separate|alag|सफल|डुप्लीकेट|डुप्लिकेट|फिजिकल|अलग) )*(?:"
            + forms
            + r")(?![\wऀ-ॣ])",
            digits(number_words(q)),
        )
        if len(matches) == 1 and 1 < int(matches[0]) <= 100:
            return int(matches[0])
    return 1


def compare(rows, q, lang, op):
    bases = {basis(r) for r in rows}
    want = requested(q)
    if len(bases) != 1 or None in bases:
        return ""
    unit, _, _, tax, cap, attr = bases.pop()
    amounts = [Decimal(str(r["value"])) for r in rows]
    suffix = " + " + tax if tax and tax != "inclusive" else ""

    def label(n):
        return (
            "₹" + number(n) + suffix
            if unit == "INR"
            else (f"{n:.2f}" if attr == "markup" and n % 1 else number(n))
            + " percentage point"
            + ("s" if n != 1 else "")
        )

    if want == "sum":
        if (
            unit != "INR"
            or cap
            or attr in ("minimum balance", "limit", "minimum deposit")
        ):
            return ""
        total = label(sum(amounts))
        return choose(
            lang, f"The total is {total}.", f"कुल शुल्क {total} है।", f"Total {total} hai."
        )
    output = []
    if want in ("lowest", "highest"):
        extreme = (min if want == "lowest" else max)(amounts)
        winners = [
            values(r, lang)["product"]
            for r, n in zip(rows, amounts, strict=True)
            if n == extreme
        ]
        names = " and ".join(winners)
        tied = len(winners) > 1
        adjective = "lowest" if want == "lowest" else "highest"
        what = "cap" if cap else "fee" if unit == "INR" else "rate"
        output.append(
            choose(
                lang,
                f"{names} {'tie for' if tied else 'has'} the {adjective} {what}.",
                f"{names} का {what} सबसे {'कम' if want == 'lowest' else 'अधिक'} है"
                + (" और बराबर है।" if tied else "।"),
                f"{names} ka {what} sabse {'kam' if want == 'lowest' else 'zyada'} hai"
                + (" aur barabar hai." if tied else "."),
            )
        )
    if len(rows) == 2 or want == "difference" or op == "difference":
        diff = max(amounts) - min(amounts)
        if diff == 0:
            output.append(
                choose(
                    lang,
                    "The values are the same.",
                    "दोनों में कोई अंतर नहीं है।",
                    "Dono mein koi farak nahi hai.",
                )
            )
        else:
            value = label(diff)
            if attr == "markup" and len(rows) == 2 and want == "difference":
                low, high = [
                    values(r, lang)["product"]
                    for r in sorted(rows, key=lambda r: r["value"])
                ]
                return choose(
                    lang,
                    f"{low} is {value} less than {high}.",
                    f"{low} का मार्कअप {high} से {value} कम है।",
                    f"{low} ka markup {high} se {value} kam hai.",
                )
            subject = "highest and lowest " if len(rows) > 2 else ""
            output.append(
                choose(
                    lang,
                    f"The {subject}{'cap ' if cap else ''}difference is {value}.",
                    f"अंतर {value} है।",
                    f"Farak {value} hai.",
                )
            )
    return " ".join(output)


def threshold(r, frame, lang):
    if (
        r["attribute"] not in ("minimum deposit", "minimum balance")
        or r["unit"] != "INR"
        or not basis(r)
        or len(frame.get("amount", [])) != 1
    ):
        return ""
    enough = frame["amount"][0] >= r["value"]
    return choose(
        lang,
        "That meets the published minimum."
        if enough
        else "That falls below the published minimum.",
        "यह न्यूनतम राशि पूरी होती है।" if enough else "यह न्यूनतम राशि से कम है।",
        "Minimum poora hota hai." if enough else "Yeh minimum se kam hai.",
    )


def eligibility(p, q, lang):
    """Check one explicit age criterion, never imply overall approval."""
    from dialogue.quantities import caller_age

    age = caller_age(q)
    if age is None or "eligibility" not in " ".join(p["section"]).lower():
        return ""
    rule = re.fullmatch(
        r"The (?:child|applicant) is (below|above|at least) (\d+) years of age\.?",
        p["text"],
        re.IGNORECASE,
    )
    if not rule:
        return ""
    n = int(rule[2])
    met = {"below": age < n, "above": age > n, "at least": age >= n}[rule[1].lower()]
    return choose(
        lang,
        "The age criterion is met." if met else "The age criterion is not met.",
        "उम्र की शर्त पूरी होती है।" if met else "उम्र की शर्त पूरी नहीं होती।",
        "Age criterion poora hota hai." if met else "Age criterion poora nahi hota.",
    )
