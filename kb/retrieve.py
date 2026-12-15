"""Rank public KB rows independently of the small demo-template catalogue."""

import math
import re
from collections import Counter
from functools import cache

from kb.phrasing import normalise
from kb.search import DATE, index, months, slab_id

# Prefer an unambiguous English expansion to a guessed product. The original
# question, including any constraints, always goes to the answer writer.
ALIASES = {
    "minimum balance": r"minimum required balance",
    "average monthly balance": r"amb|mab|औसत मासिक बैलेंस",
    "average quarterly balance": r"aqb|qab",
    "credit card": r"cc|सीसी",
    "personal loan": r"pl",
    "mutual fund": r"mf|म्यूचुअल फंड|म्युचुअल फंड",
    "insurance": r"बीमा|bima|beema",
    "cash": r"नकद|कैश",
    "advance": r"एडवांस|अग्रिम",
    "withdrawal": r"निकासी|nikaasi|nikasi|withdraw",
    "daily": r"रोज़?|दैनिक|roz",
    "limit": r"सीमा|लिमिट",
    "reward": r"रिवॉर्ड|रिवार्ड",
    "currency": r"मुद्रा|currencies",
    "markup": r"mark up|मार्कअप|forex|fx",
    "kid": r"child|children|बच्चों|बच्चे|बच्चा|bachchon|bachche|kids",
    "women": r"women['’]s|महिला|महिलाओं",
    "income": r"आय|aamdani",
    "proof": r"प्रमाण",
    "replacement": r"replace|बदलने|रिप्लेसमेंट",
    "ltv": r"loan to value",
    "gst": r"जीएसटी|जी एस टी",
    "green": r"ग्रीन|हरा",
    "vetta": r"वेट्टा|वेटा",
    "swadesh": r"स्वदेश",
    "zenith": r"जेनिथ|ज़ेनिथ",
    "plus": r"प्लस",
    "urban": r"अर्बन|शहरी",
    "core": r"कोर",
    "world": r"वर्ल्ड",
    "late payment": r"देर से भुगतान|देरी से भुगतान|late fees?",
    "usd": r"dollars?|डॉलर",
    "eur": r"euros?|यूरो",
    "collateral": r"secured|girvi|गिरवी",
    "senior": r"varishth|varisth|buzurg",
    "regular": r"aam|saamanya",
    "rd": r"recurring deposit|आर\.? ?डी|आवर्ती जमा|रिकरिंग डिपॉजिट",
    "locker": r"लॉकर|लाकर",
    "annual": r"yearly|per annum|each year|per year|सालाना|वार्षिक",
    "rent": r"किराया|rentals?",
    "loan": r"लोन|ऋण|karz",
    "gold": r"गोल्ड|सोने|सोना|sona",
    "emi": r"ईएमआई|ई एम आई",
    "kisan": r"किसान",
    "vikaas": r"विकास|vikas",
    "neft": r"एनईएफटी",
    "rtgs": r"आरटीजीएस",
    "imps": r"आईएमपीएस",
    "cheque": r"चेक|checkbook",
    "education": r"educational|शिक्षा",
    "personal": r"पर्सनल",
    "instalment": r"installments?|किस्त|किश्त|kis[h]?t",
    "amount": r"रकम|राशि",
    "tenure": r"duration|अवधि",
    "maximum": r"max|अधिकतम|zyada se zyada|ceiling|cap",
    "minimum": r"least|min|floor|kamse kam",
    "fees": r"fees?|charges?|costs?|price|pricing|bill",
    "month": r"monthly|मासिक",
    "document": r"paperwork|दस्तावेज़?|कागजात|kagaz|kaagaz",
    "eligibility": r"eligible|qualify|पात्रता",
    "extra large": r"xl",
    "car": r"कार",
    "new": r"नया|नई|नए|नये|नयी|naya|naye|nayi|brand new",
    "used": r"second hand|pre owned|पुरान[ीाे]|purani|purana|purane",
    "interest": r"byaaj|byaj|byaaz|biaj|vyaj|vyaaj",
    "carat": r"carats?|karats?|कैरेट",
    "purity": r"pure|शुद्धता|shuddhata",
    "inward": r"receive|incoming",
    "outward": r"send|outgoing|bheju",
    "category": r"श्रेणी",
    "discount": r"छूट",
    "small": r"छोटे|छोटा",
    "altura": r"आल्टुरा|अल्टुरा",
    "duplicate": r"duplication",
    "redemption": r"redeem|रिडेम्प्शन|रिडेम्पशन",
    "conversion": r"convert",
    "overlimit": r"लिमिट पार",
    "jewellery": r"jewelry|गहनों|गहने",
    "xpress": r"एक्सप्रेस",
    "book": r"बुक",
    "large": r"बड़ा|बड़े",
    "joining": r"admission",
    "tractor": r"ट्रैक्टर|ट्रेक्टर",
    "rupees": r"रुपये|रुपए",
    "issue": r"issuance|issuing|issued|जारी",
    "year": r"वर्षों",
    "age": r"उम्र|आयु|umar|umr|old|older",
    "include": r"included|comes with|inclusion|accompanies",
    "application": r"applying|apply|आवेदन",
    "repayment": r"repay",
}
FORMS = re.compile(
    r"(?<![\wऀ-ॣ])(?:"
    + "|".join(f"(?P<f{i}>{v})" for i, v in enumerate(ALIASES.values()))
    + r")(?![\wऀ-ॣ])"
)
STOP = frozenset(
    """
kitni is tell ka to does bank batao be for can hai much would pe want per hain it from as in get or
ki a about at how me an ko that please ke i should au with there you could hi my will do par of bhi
who are kitna and if need what se mein kya on one which the any this
""".split()  # noqa: SIM905
)
UNSAFE = re.compile(
    r"\b(?:otp|cvv|pin|password|passcode|phone|helpline|mobile number)\b|https?://|@|\d{8,}",
    re.IGNORECASE,
)


def canonical(text):
    text = normalise(text)
    text = FORMS.sub(lambda m: tuple(ALIASES)[int(m.lastgroup[1:])], text)
    return re.sub(r"\b(zenith|altura)\s*(?:plus|\+)", r"\1plus", text)


def terms(text):
    return {
        w
        if w in {"vikaas", "imps", "access", "alturaplus", "zenithplus", "xpress"}
        else w.removesuffix("s")
        for w in re.findall("[a-z]+", canonical(text))
        if w not in STOP and len(w) > 1
    }


def section(p):
    return " ".join(re.sub(r"^\d+\.?\s+", "", s) for s in p["section"])


def body(p):
    # Row and section ordinals are not facts. Keep the original passage
    # untouched for the citation and the independent digest check.
    text = p["text"]
    if p["page"]:
        text = re.sub(r"^(?:\d+|[a-z][.)]?)\s*\|\s*", "", text)
    return text


@cache
def documents():
    rows = []
    df = Counter()
    for p, _, _ in index():
        text, title = body(p), section(p)
        if (
            not text
            or text.casefold() in {s.casefold() for s in p["section"]}
            or UNSAFE.search(text + " " + title)
            or (p["page"] and p["effective_date"] != DATE)
        ):
            continue
        b, t = terms(text), terms(title)
        rows.append((p, b, t))
        df.update(b | t)
    return rows, {w: math.log(1 + len(rows) / n) for w, n in df.items()}


def matches_vehicle(question, passage):
    """A rewrite must never supply a missing new/used distinction."""
    if not passage["id"].startswith("rates-4-0-"):
        return True
    row = terms(body(passage))
    condition = row & {"new", "used"}
    if not condition:
        return True
    original = terms(question)
    if not condition <= original & {"new", "used"}:
        return False
    return (row & {"wheeler", "car", "tractor"}) == (
        original & {"wheeler", "car", "tractor"}
    ) and (
        "wheeler" not in row
        or (row & {"two", "three"}) == (original & {"two", "three"})
    )


VARIANTS = frozenset(
    [
        "kid",
        "women",
        "shakti",
        "royale",
        "platinum",
        "world",
        "digital",
        "value",
        "kisan",
        "swadesh",
        "vikaas",
        "ivy",
        "eternity",
        "vetta",
        "altura",
        "alturaplus",
        "zenith",
        "zenithplus",
        "lit",
        "xcite",
        "gold",
        "personal",
        "education",
        "tractor",
        "green",
        "fcnr",
        "nre",
        "nro",
        "rd",
        "neft",
        "rtgs",
        "imps",
    ]
)


def retrieve(question, subject="", aspect="", limit=9):
    """IDF-weighted search over headings and bodies, with table-specific ranks."""
    rows, weights = documents()
    original = terms(question)
    product, property_words = terms(subject), terms(aspect)
    keys = original | product | property_words
    query = canonical(f"{question} {subject} {aspect}")
    rate = bool(
        keys
        & {
            "rate",
            "interest",
            "fee",
            "rent",
            "charge",
            "minimum",
            "penalty",
            "markup",
            "conversion",
            "balance",
        }
    )
    residence = "nre" if "nre" in keys else "nro" if "nro" in keys else "domestic"
    slab = slab_id(months(question), residence) if "fd" in keys else None
    ranked = []
    for p, b, t in rows:
        hits = (b | t) & keys
        if not hits or (product and not product & hits):
            continue
        if (
            p["id"].startswith(("rates-2-0-", "rates-3-0-"))
            and "fd" in keys
            and slab
            and p["id"] != slab
        ):
            continue
        score = sum(weights[w] * (1.3 if w in b else 1) for w in hits)
        variants = keys & VARIANTS
        score += 9 * len(hits & variants)
        if variants and not hits & variants:
            score -= 14
        if hits & variants & t:
            score += 5
        if "world" in t and "world" not in keys:
            score -= 9
        if "comparison" in t and "compare" not in keys:
            score -= 5
        if keys & {"annual", "joining"} and "fee" in keys and "annual" in t:
            score += 7
        if keys & {"senior", "regular"} and "fd" in keys and slab and p["id"] != slab:
            score -= 10
        if p["page"] and "balance" in keys and "balance" in t:
            score += 9
        if p["page"] and p["effective_date"] in query:
            score += 4
        if product:
            score += 9 * len(product & hits) / len(product)
        if property_words:
            score += 6 * len(property_words & hits) / len(property_words)
        if p["page"] and rate:
            score += 4
        if p["id"] == slab:
            score += 50
        if (
            "locker" in keys
            and "locker" in t
            and "rent" in t
            and "discount" not in keys
        ):
            score += 5
        if "discount" in keys and "discount" in b:
            score += 7
        if "rd" in keys and "rd" in t:
            score += 8
        if {"minimum", "maximum", "age", "tenure"} & keys and re.search(r"\d", body(p)):
            score += 1
        if "maximum" in keys and "up to" in p["text"].lower():
            score += 2
        if "gold" in keys and "gold" in t and "loan" in keys and "loan" in t:
            score += 3
        if "savings" in query and "loan" in t and "loan" not in keys:
            score -= 3
        if "age" in keys and "age" in b and "year" in b:
            score += 16
        if "tenure" in keys and "tenure" in hits and ("year" in b or "month" in b):
            score += 10
        if "fd" in keys and not slab and "tenure" in keys and "tenure" in b:
            score += 10
        if "amount" in keys and "amount" in b and "start" in b:
            score += 4
        if "-t" in p["id"]:
            score -= 2  # Prefer complete product paragraphs over summary tables.
        if len(hits) >= 2 or max(weights[w] for w in hits) > 4.6:
            ranked.append((score, p))
    ranked.sort(key=lambda x: -x[0])
    return [p for _, p in ranked[:limit]]
