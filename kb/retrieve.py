"""Rank public KB rows independently of the small demo-template catalogue."""

import math
import re
from collections import Counter
from functools import cache

from kb.facets import age, covers, slab, tenures
from kb.phrasing import normalise
from kb.search import DATE, index

# Prefer an unambiguous English expansion to a guessed product. The original
# question, including any constraints, always goes to the answer writer.
ALIASES = {
    "chartered accountant": r"ca",
    "company secretary": r"company secretaries|cs",
    "mbl": r"micro business loan",
    "canadian cad": r"canadian",
    "wedding": r"shaadi|shadi|शादी",
    "consolidation": r"combine|consolidate",
    "crore": r"करोड़|करोड",
    "demand draft": r"dd|ड्राफ्ट",
    "current": r"चालू|करंट",
    "salary": r"सैलरी|वेतन",
    "extra": r"अतिरिक्त|additional",
    "percent": r"प्रतिशत|फ़ीसदी",
    "quarter": r"quarterly|तिमाही",
    "foreign": r"विदेश|विदेशी",
    "ixigo": r"इक्सिगो",
    "spont": r"स्पॉन्ट",
    "nomo": r"नोमो",
    "file": r"फाइल|फ़ाइल",
    "nomination": r"नामांकन",
    "trading": r"ट्रेडिंग",
    "demat": r"डीमैट",
    "integratedaccount": r"3[ -]in[ -]1|थ्री इन वन|तीन इन वन|three in one",
    "balloon": r"बैलून",
    "construction": r"निर्माण|build|बनाने",
    "land": r"जमीन|ज़मीन|plot",
    "home": r"घर|होम|housing",
    "institution": r"संस्था|institutional",
    "health": r"स्वास्थ्य",
    "investment": r"निवेश|investing",
    "upi": r"यूपीआई|यू पी आई",
    "business": r"व्यापार|कारोबारी|व्यवसाय",
    "nav": r"एनएवी",
    "redeem": r"भुनाने|बेचने",
    "transfer": r"भेजने|हस्तांतरण",
    "payment": r"भुगतान",
    "overdue": r"अतिदेय|बकाया|past due",
    "documentation": r"दस्तावेजी|दस्तावेज़ी",
    "administration": r"प्रशासन|administrative",
    "minimum balance": r"minimum required balance",
    "average monthly balance": r"amb|mab|औसत मासिक बैलेंस",
    "average quarterly balance": r"aqb|qab",
    "credit card": r"cc|सीसी",
    "personal loan": r"pl",
    "mutual fund": r"mf|म्यूचुअल फंड|म्युचुअल फंड",
    "insurance": r"बीमा|bima|beema",
    "cash": r"नकदी|नकद|कैश",
    "advance": r"एडवांस|अग्रिम",
    "withdrawal": r"निकासी|nikaasi|nikasi|withdraw",
    "daily": r"रोज़?|दैनिक|roz",
    "limit": r"सीमा|लिमिट",
    "reward": r"रिवॉर्ड|रिवार्ड",
    "currency": r"मुद्रा|currencies",
    "markup": r"mark up|मार्कअप|फॉरेक्स|फोरेक्स|forex|fx",
    "kid": r"child|children|बच्चों|बच्चे|बच्चा|bachchon|bachche|kids|किड्स",
    "women": r"women['’]s|महिला|महिलाओं",
    "income": r"आय|aamdani",
    "proof": r"प्रमाण",
    "replacement": r"replace|बदलने|रिप्लेसमेंट",
    "ltv": r"loan to value",
    "gst": r"जीएसटी|जी एस टी|वस्तु एवं सेवा कर",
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
    "regular": r"aam|saamanya|नियमित|साधारण",
    "rd": r"recurring deposits?|आर\.? ?डी|आवर्ती जमा|रिकरिंग डिपॉजिट",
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
    "instalment": r"installments?|किस्तें?|किस्त|किश्त|kis[h]?t|contribution",
    "amount": r"रकम|राशि",
    "tenure": r"duration|period|अवधि",
    "maximum": r"max|अधिकतम|zyada se zyada|ceiling|cap",
    "minimum": r"least|min|floor|kamse kam|सबसे छोटी|shortest",
    "fees": r"fees?|charges?|costs?|price|pricing|bill",
    "month": r"monthly|मासिक",
    "document": r"documentation|paperwork|दस्तावेज़?|कागजात|kagaz|kaagaz",
    "eligibility": r"eligible|qualify|पात्रता",
    "extra large": r"xl",
    "car": r"कार",
    "new": r"नया|नई|नए|नये|नयी|naya|naye|nayi|brand new",
    "used": r"second hand|pre owned|पुरान[ीाे]|purani|purana|purane",
    "interest": r"byaaj|byaj|byaaz|biaj|vyaj|vyaaj",
    "carat": r"carats?|karats?|कैरेट",
    "purity": r"pure|शुद्धता|shuddhata",
    "inward": r"receive|incoming|इनवर्ड|इनवार्ड|आवक",
    "outward": r"send|outgoing|bheju|आउटवर्ड|आउटवार्ड|जावक|outwards",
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
    "repayment": r"repay|चुकाने|पुनर्भुगतान",
}
FORMS = re.compile(
    r"(?<![\wऀ-ॣ])(?:"
    + "|".join(f"(?P<f{i}>{v})" for i, v in enumerate(ALIASES.values()))
    + r")(?![\wऀ-ॣ])"
)
STOP = frozenset(
    """
का की के से में और है क्या कितना कितने कितनी पर लिए को या ये वो मुझे आप मैं हैं से कैसे करें वाले अगर यह लिए जो भी तो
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
        if w
        in {"vikaas", "imps", "rtgs", "access", "alturaplus", "zenithplus", "xpress"}
        else w.removesuffix("s")
        for w in re.findall(r"[a-z]+|[ऀ-ॣ॰-ॿ]+|[0-9]+", canonical(text))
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
        "integratedaccount",
        "institution",
        "nomo",
        "spont",
        "ixigo",
        "mbl",
        "smartloan",
        "biz",
        "fcnr",
        "xpress",
        "secretary",
        "home",
        "mutual",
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


def retrieve(question, subject="", aspect="", limit=9, *, vector=None):
    """Weighted lexical search and cross-language reciprocal rank fusion."""
    rows, weights = documents()
    keys = terms(f"{question} {subject} {aspect}")
    variants = keys & VARIANTS
    pricing = keys & {
        "rate",
        "interest",
        "fee",
        "annual",
        "rent",
        "markup",
        "balance",
        "processing",
        "gst",
    }
    tenor = tenures(question)
    residence = next((k for k in ("nre", "nro") if k in keys), "domestic")
    if (age(question) or 0) >= 60:
        keys.add("senior")
    if "fd" in keys and "rd" in keys:
        variants.discard("rd")
    ranked = []
    for p, b, t in rows:
        hits = (b | t) & keys
        if not hits:
            continue
        score = sum(weights[w] * (1.35 if w in b else 1) for w in hits)
        score += 10 * len(variants & hits) + 4 * len(variants & t)
        if variants and not hits & variants:
            score -= 9
        if p["page"] and pricing:
            score += 4
        if slab(p):
            if (
                not tenor
                or residence not in t
                or not keys & {"fd", "deposit", "nre", "nro"}
                or not any(covers(p, n) for n in tenor)
            ):
                continue
            score += 80
        if "age" in keys and "year" in b and "age" in b:
            score += 12
        if "tenure" in keys and "tenure" in hits and b & {"year", "month", "day"}:
            score += 9
        if keys & {"maximum", "minimum", "amount", "age", "rate", "fee"} and re.search(
            r"\d", body(p)
        ):
            score += 2
        if "annual" in keys and "annual" in t:
            score += 6
        if "world" in t and "world" not in keys:
            score -= 8
        if (
            keys & {"minimum", "maximum"} & b
            and keys & {"fd", "rd", "deposit", "loan"} & b
        ):
            score += 8
        if p["text"] in p["section"]:
            score -= 4
        ranked.append((score, p))
    ranked.sort(key=lambda x: (-x[0], x[1]["id"]))
    lexical = [p for _, p in ranked[:80]]
    if vector is None:
        return lexical[:limit]
    from kb.hybrid import nearest

    scores = Counter()
    table = {}
    for results in (lexical, nearest(vector, 80)):
        for i, p in enumerate(results):
            if slab(p) and (
                residence not in terms(section(p))
                or not any(covers(p, n) for n in tenor)
            ):
                continue
            table[p["id"]] = p
            scores[p["id"]] += 1 / (12 + i)
    # A short heading, list or exception rarely scores well in isolation.
    # Give siblings of high scoring anchors a place in the retrieved bundle.
    from kb.pack import neighbours

    for i, (key, _) in enumerate(scores.most_common(15)):
        anchor = table[key]
        for sibling in neighbours(anchor):
            if sibling["section"] == anchor["section"]:
                k = sibling["id"]
                table[k] = sibling
                scores[k] = max(scores[k], 1 / (20 + i * 0.55))
    return [table[k] for k, _ in scores.most_common(limit)]
