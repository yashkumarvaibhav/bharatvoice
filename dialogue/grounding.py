"""Check untrusted spoken clauses against their own retrieved, pinned evidence."""

import re
import unicodedata
from decimal import Decimal

from dialogue.answers import Reply, approved, approved_passages
from kb.phrasing import COUNTS
from kb.retrieve import UNSAFE, body, canonical, matches_vehicle, section, terms
from kb.search import DATE, NUMBERS, months, slab_id


class Rejected(ValueError):
    """Only the categorical reason is safe to record."""


NUMBER_WORDS = (
    NUMBERS
    | COUNTS
    | {
        "sawa": "1.25",
        "sava": "1.25",
        "सवा": "1.25",
        "डेढ़": "1.5",
        "dedh": "1.5",
        "dhai": "2.5",
        "ढाई": "2.5",
        "zero": 0,
        "nil": 0,
        "free": 0,
        "मुफ्त": 0,
        "निःशुल्क": 0,
        "muft": 0,
        "shunya": 0,
        "twenty": 20,
        "thirty": 30,
        "forty": 40,
        "fifty": 50,
        "sixty": 60,
        "ninety": 90,
        "bees": 20,
        "बीस": 20,
        "पचास": 50,
        "pachaas": 50,
    }
)
SCALE = {"lakh": 100000, "crore": 10000000, "thousand": 1000, "hundred": 100}
DIGITS = re.compile(
    r"(?<![\wऀ-ॣ])(?:"
    + "|".join(sorted(NUMBER_WORDS, key=len, reverse=True))
    + r")(?![\wऀ-ॣ])"
)
QUANTITY = re.compile(
    r"(₹\s*)?(\d+(?:\.\d+)?)\s*(?:(lakh|crore|thousand|hundred)\b)?\s*(%|year|month|day|week|rupees|carat|unit|times|visit)?"
)
ROMAN = re.compile(
    r"\b(?=[IVXLCDM]+\b)M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})(?=\s+(?:months?|years?|days?|saal|mahine|lakh|crore|percent|rupees)|%)"
)


def roman(m):
    values = ["IVXLCDM".index(c) for c in m[0]]
    nums = [int("1" + "0" * (v // 2)) * (5 if v % 2 else 1) for v in values]
    return str(
        sum(-v if v < w else v for v, w in zip(nums, nums[1:] + [0], strict=True))
    )


def numeric_text(text):
    text = ROMAN.sub(roman, unicodedata.normalize("NFKC", text))
    text = canonical(text)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"\b(?:rs\.?|inr)\s*(?=\d)|\brs\b", "₹", text)
    text = re.sub(r"\b(?:crores?|cr|karod|karor)\b|करोड़|करोड", "crore", text)
    text = re.sub(
        r"\b(?:percent(?:age)?|per cent|pratishat)\b|प्रतिशत|फ़ीसदी|फीसदी", "%", text
    )
    text = re.sub(r"\bdays?\b|\bdin\b|दिन", "day", text)
    text = re.sub(r"carats?|कैरेट|karat", "carat", text)
    text = re.sub(r"(?:no fees|no charge|no cost|निशुल्क|बिना शुल्क)", "zero", text)
    return DIGITS.sub(lambda m: str(NUMBER_WORDS[m[0]]), text)


def quantities(text):
    result = set()
    for match in QUANTITY.finditer(numeric_text(text)):
        currency, number, scale, unit = match.groups()
        value = Decimal(number) * SCALE.get(scale, 1)
        if unit == "year":
            unit, value = "month", value * 12
        if currency or scale or unit == "rupees":
            if unit and unit != "rupees":
                raise Rejected("units")
            unit = "money"
        result.add((unit or "count", value))
    return result


# This is a closed set of connectors and translations, never an open list of
# product names. Any other content word must occur in the cited row/heading.
CONNECTORS = frozenset(
    """
a an the and or to with for of in from at on into by per as if only also up than between is are be
has have can may must you your it this that its there here get need required comes includes include
offers offer opened खोल khol saath karte provide provides obtain needed necessary must required listed submit present need carry use using used choose show
open opening kholna kholne lagte lagenge dono aapke aapki apne aur bhi hain hona hote dene
चाहिए ज़रूरत ज़रूरी चाहिए दोनों रखने अपने लिए होना कराने करें इस्तेमाल ज़रूरत जरूरत करने के
require requires brand ceiling ho honi hona kholne kehte ya usse jo bhi ya milega chalega bhar hoga plus
होगा होनी करते करनी होता हों कमसे फिलहाल समय शर्त जरूरत चाहिए तक चाहिए
published stated listed maximum upper lower category सबसे छोटी शुरुआती ऊपरी ए बी सी डी हाँ haan yes ye karni
starts start offered available applies apply costs cost charges charged fees rate annual minimum
maximum limit age amount rupees bank au aap aapka aapko ke ki ka ko hai hain hota hoti hote tak se
aur par pe mein me liye liya lagta lagti lagte milta milti milte chahiye sakta sakti sakte rakhna
padega dena dene karna karne karein zaroori bhi har sirf kam zyada jyada kaafi jata jati waqt keval
shuru umar umr saalana saal bar baar wala wali के की का पर में को और या तक से लिए है हैं थी होता
होती होते हो जाता जाती भी आप आपको सकती सकते सकता पड़ता पड़ती देना करने करना लगता लगती लगते मिलती
मिलता मिलते चाहिए केवल हर प्रति साथ कम अधिक ज्यादा ज़्यादा बीच अधिकतम जरूरी ज़रूरी रखना शुरू अंत समय
लागू शामिल उपलब्ध बैंक आपके इसकी इसका सही तहत लिया रुपये शुल्क होगी रहता जाएगा बताई अनुसार रखा पूरी
""".split()  # noqa: SIM905
)
TRANSLATE = {
    "आय": "income",
    "स्रोत": "source",
    "स्थिर": "steady",
    "ऑनलाइन": "online",
    "संभालते": "managed",
    "अनुभवी": "experienced",
    "पिकअप": "pickup",
    "काउंटर": "counter",
    "नवीनीकरण": "renewal",
    "प्रमाण": "proof",
    "पते": "address",
    "facility": "service",
    "manage": "managed",
    "ceiling": "maximum",
    "needed": "required",
    "papers": "document",
    "applicants": "customer",
    "applicant": "customer",
    "obtain": "get",
    "necessary": "required",
    "redeemed": "redemption",
    "redeeming": "redemption",
    "usual": "generally",
    "usually": "generally",
    "prevailing": "current",
    "applicable": "current",
    "ownership": "own",
    "owned": "own",
    "owner": "own",
    "electronic": "digital",
    "web": "online",
    "repaying": "repayment",
    "borrower": "customer",
    "environmental": "environmentally",
    "protects": "protection",
    "picked": "pickup",
    "delivered": "delivery",
    "दस्तावेज": "document",
    "कागज़ात": "document",
    "आधार": "aadhaar",
    "पैन": "pan",
    "मालिक": "own",
    "गिरवी": "pledge",
    "खाता": "account",
    "खोलने": "open",
    "निवेश": "investment",
    "उम्र": "age",
    "आयु": "age",
    "अवधि": "tenure",
    "किराया": "rent",
    "राशि": "amount",
    "किस्त": "instalment",
    "कार्ड": "card",
    "आवेदन": "application",
    "लेने": "loan",
    "मासिक": "month",
    "सालाना": "annual",
    "वार्षिक": "annual",
    "लागू": "applicable",
    "कर": "tax",
    "गहने": "jewellery",
    "गहनों": "jewellery",
    "शुद्धता": "purity",
    "कैरेट": "carat",
    "नकद": "cash",
    "चेक": "cheque",
    "घर": "doorstep",
    "सुविधा": "service",
    "ग्राहक": "customer",
    "दस्तावेज़": "document",
    "छूट": "discount",
    "जारी": "issue",
    "बुक": "book",
    "रखने": "maintain",
    "प्रतिशत": "percent",
    "जमा": "deposit",
    "छोटे": "small",
    "छोटा": "small",
    "श्रेणी": "category",
    "वर्ग": "category",
    "आउटवर्ड": "outward",
    "अतिरिक्त": "additional",
    "भुगतान": "payment",
    "गोल्ड": "gold",
    "न्यूनतम": "minimum",
    "समाप्ति": "maturity",
    "mature": "maturity",
    "applying": "application",
    "applied": "apply",
    "maximum": "limit",
    "old": "age",
    "age": "age",
    "qualify": "eligibility",
    "yearly": "annual",
    "including": "include",
    "redemption": "redemption",
    "redeem": "redemption",
    "rewards": "reward",
    "savings": "saving",
    "saving": "saving",
    "documentation": "document",
    "proof": "proof",
    "karat": "carat",
    "instant": "instant",
    "conversion": "conversion",
    "convert": "conversion",
    "kist": "instalment",
    "jama": "deposit",
    "mahina": "month",
    "saalana": "annual",
    "kiraya": "rent",
    "umar": "age",
    "umr": "age",
    "रकम": "amount",
    "pledged": "pledge",
    "सीमा": "ceiling",
    "शुरुआत": "start",
    "सीमित": "limit",
}


def vocabulary(text):
    words = re.findall(r"[a-z]+|[ऀ-ॣ॰-ॿ]+", numeric_text(text))
    return {
        TRANSLATE.get(w, w).removesuffix("s")
        for w in words
        if w not in CONNECTORS and w not in SCALE
    }


def check_clause(text, p, question):
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(text) > 280
        or UNSAFE.search(text)
        or re.search(
            r"[{}\[\]@#]|https?:|\b(?:guaranteed|approved|activated|blocked|processed|successfully|transferred)\b|सफल|मंजूर",
            text,
            re.IGNORECASE,
        )
    ):
        raise Rejected("unsafe")
    if not matches_vehicle(question, p):
        raise Rejected("vehicle")
    evidence = section(p) + " " + body(p)
    if (
        re.search(r"[％%]|percent|प्रतिशत|फीसदी|pratishat", text, re.IGNORECASE)
        and not p["page"]
        and not (
            "discount" in canonical(text)
            and "discount" in canonical(body(p))
            and not re.search("rate|interest|ब्याज", text, re.IGNORECASE)
        )
    ):
        raise Rejected("undated_rate")
    allowed = quantities(evidence)
    # Some columns omit the currency symbol. Only dated monetary tables
    # may turn bare amounts into rupees. Never treat a percent as a fee.
    if p["page"] and p["section"][0] in {
        "Locker annual rent",
        "Credit cards",
        "Debit cards",
        "Domestic savings account",
    }:
        allowed |= {("money", v) for unit, v in allowed if unit == "count"}
    given = quantities(text)
    if (
        "processing" in terms(question)
        and "loan" in terms(evidence)
        and not any(unit in {"money", "%"} or value == 0 for unit, value in given)
    ):
        raise Rejected("fee")
    if not given <= allowed:
        raise Rejected("quantity")
    if terms(evidence) & {"month", "year"}:
        evidence += " year month"
    if "annual" in canonical(evidence):
        evidence += " year"
    if "खाता" in text and "saving" in canonical(evidence):
        evidence += " account"
    if "%" in evidence and "interest" in canonical(evidence):
        evidence += " p.a."
    if "transfer" in canonical(evidence):
        evidence += " transaction"
    if "up to" in evidence.lower() or "upto" in evidence.lower():
        evidence += " limit ceiling"
    if "eligibility" in evidence.lower():
        evidence += " customer"
    if "repair" in evidence.lower():
        evidence += " covers"
    if vocabulary(text) - vocabulary(evidence):
        raise Rejected("name_or_word")
    if not given and not vocabulary(text):
        raise Rejected("empty")
    if re.search(
        r"\b(?:no|without|not|nahi|nahin)\b|नहीं|बिना", text, re.IGNORECASE
    ) and not re.search(
        r"\b(?:no|without|not|nil|free|unsecured)\b", evidence, re.IGNORECASE
    ):
        raise Rejected("polarity")
    if p["page"] and p["effective_date"] != DATE:
        raise Rejected("date")
    if re.search(r"(?<!\d)-\s*(?:₹|\d)|[<>]\s*[a-zA-Z]", text):
        raise Rejected("unsafe")
    if "fee" in terms(text) and not (
        terms(evidence)
        & {
            "fee",
            "processing",
            "penalty",
            "rent",
            "redemption",
            "nil",
            "markup",
            "conversion",
        }
        or p["section"][0] == "Debit cards"
    ):
        raise Rejected("fee")
    if p["id"] == "rates-5-0-29":
        # Legacy replay format must also bind the two distinct monetary roles.
        norm = numeric_text(text)
        for role, value in (("minimum", 10), ("maximum", 1300)):
            match = re.search(rf"\b{role}\s*(?:of|is|:)?\s*₹?\s*(\d+(?:\.\d+)?)", norm)
            if not match or Decimal(match[1]) != value:
                raise Rejected("relation")
        if ("%", Decimal(15)) not in given:
            raise Rejected("relation")
    if p["id"] in {"rates-7-0-5", "rates-7-0-6", "rates-7-0-7"}:
        q = canonical(question)
        if "inward" in q and any(v != 0 for _, v in given):
            raise Rejected("column")
        if "outward" in q and ("count", 0) in given:
            raise Rejected("column")
    if p["id"] == "rates-5-0-34":
        instant = "instant" in canonical(question)
        xpress = "xpress" in canonical(question)
        if instant != xpress:
            fields = body(p).split("Instant EMI")
            if not given <= quantities(fields[int(instant)]):
                raise Rejected("column")
    if p["id"].startswith("rates-4-1-"):
        question = re.sub(
            r"([एबीसडी]+) श्रेणी",
            lambda m: (
                {"ए": "A", "बी": "B", "सी": "C", "डी": "D"}.get(m[1], m[1]) + " श्रेणी"
            ),
            question,
        )
        column = re.search(
            r"\b(?:category|type|class|श्रेणी|वर्ग)\s*([abcd])\b|\b([abcd])\s*(?:श्रेणी|वर्ग)",
            question.lower(),
        )
        if column:
            value = body(p).split("|")[1 + "abcd".index(column[1] or column[2])]
            if any(n != Decimal(value.strip()) for _, n in given):
                raise Rejected("column")
    if p["id"].startswith(("rates-2-0-", "rates-3-0-")) and "fd" in terms(question):
        q = canonical(question)
        residence = "nre" if "nre" in q else "nro" if "nro" in q else "domestic"
        term = months(q)
        if (
            not term
            or p["id"] != slab_id(term, residence)
            or re.search("crore|करोड़|non callable", q)
        ):
            raise Rejected("slab")
        cells = body(p).split("|")
        senior = "senior" in q or "senior" in canonical(text)
        if residence != "domestic" and senior:
            raise Rejected("slab")
        if not {c for c in given if c[0] == "%"} <= quantities(
            cells[2 if senior else 1]
        ):
            raise Rejected("column")
    if p["section"][0] == "Loans" and p["page"]:
        cells = body(p).split("|")
        if len(cells) >= 3:
            index = (
                -1
                if "processing" in canonical(question)
                or "processing" in canonical(text)
                and "interest" not in canonical(question)
                else -2
            )
            if not {c for c in given if c[0] == "%"} <= quantities(cells[index]):
                raise Rejected("column")


def checked(question, language, candidates, output):
    """No output is published until every clause and its source pass."""
    if not approved() or not isinstance(output, dict) or set(output) != {"parts"}:
        raise Rejected("shape")
    parts = output["parts"]
    if not isinstance(parts, list) or not 1 <= len(parts) <= 3:
        raise Rejected("abstain")
    rows = {p["id"]: p for p in candidates}
    sources = {}
    lines = []
    for part in parts:
        if (
            not isinstance(part, dict)
            or set(part) != {"id", "text"}
            or not isinstance(part["id"], str)
        ):
            raise Rejected("shape")
        p = rows.get(part["id"])
        if not p or p != approved_passages().get(part["id"]):
            raise Rejected("citation")
        check_clause(part["text"], p, question)
        lines.append(part["text"].strip())
        sources[p["id"]] = p
    text = " ".join(lines).replace("|", ",")
    if language == "hi" and not re.search("[अ-ह]", text):
        raise Rejected("language")
    if language == "hinglish" and (
        re.search("[अ-ह]", text)
        or not re.search(
            r"\b(?:hai|hain|hota|hoti|ka|ki|ke|se|mein|par|liye|tak|lagta|lagti|chahiye|milta)\b",
            text.casefold(),
        )
    ):
        raise Rejected("language")
    if language == "en" and re.search("[अ-ह]", text):
        raise Rejected("language")
    if len(text) > 420:
        raise Rejected("length")
    if any(p["page"] for p in sources.values()):
        text += (
            " "
            + {
                "hi": f"{DATE} से लागू।",
                "en": f"Effective {DATE}.",
                "hinglish": f"{DATE} se lagu.",
            }[language]
        )
    return Reply(language, "answer", text, citations=tuple(sources.values()))
