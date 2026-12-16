"""Local speech for SIMULATED claims and transfers. Never read audit labels aloud."""

import re

from dialogue.conditions import DANGER, relation
from dialogue.evidence import language_ok
from dialogue.grounding import Rejected
from dialogue.quantities import quantities
from dialogue.row_speech import choose
from kb.retrieve import UNSAFE


def local_sentence(text, lang):
    lines = re.split(r"(?<=[?!।])\s+|(?<!Rs)(?<!p\.a)\.\s+", text.strip())
    return all(
        language_ok(line, lang)
        or (
            lang == "hinglish"
            and not re.search("[अ-ह]", line)
            and re.search(
                r"\b(?:karegi|karega|karo|karenge|kariye|sakti|bataiye|kijiye|jodti|milega)\b",
                line,
                re.IGNORECASE,
            )
        )
        for line in lines
        if line
    )


# Presence of a restriction is material in either language. Never convert a
# limited offer to an unconditional one, or interchange minimum and maximum.
GUARDS = (
    (r"\beligible\b", r"eligible|पात्र|योग्य|मान्य"),
    (r"\bonly\b", r"only|केवल|सिर्फ|ही |sirf|keval|\bhi\b"),
    (
        r"\b(?:up to|maximum|capped)\b",
        r"maximum|up to|cap|अधिकतम|तक|zyada se zyada|\btak\b",
    ),
    (r"\b(?:at least|minimum)\b", r"minimum|at least|न्यूनतम|कम से कम|kam se kam"),
    (r"\b(?:unless|except)\b", r"unless|except|छोड़|अलावा|chhod|alawa"),
    (
        r"\b(?:if|subject to)\b",
        r"\bif\b|subject to|अगर|यदि|निर्भर|शर्त|agar|shart|depend",
    ),
    (r"\b(?:not|never|cannot)\b", r"नहीं|nahi|never|not"),
)


def translation(source, spoken, lang):
    """The original contiguous passage is checked by bound.bind first."""
    amount = re.fullmatch(
        r"(Minimum|Maximum) (deposit|loan|investment|balance)(?: amount)?:\s*(?:Rs\.?|INR|₹)\s*([\d,]+)[.]?",
        source,
        re.IGNORECASE,
    )
    if amount:
        limit, product, price = amount.groups()
        minimum = limit.lower() == "minimum"
        label = choose(lang, limit, "न्यूनतम" if minimum else "अधिकतम", limit)
        noun = {"deposit": "जमा", "loan": "ऋण", "investment": "निवेश", "balance": "बैलेंस"}[
            product.lower()
        ]
        return choose(
            lang,
            source,
            f"{label} {noun} राशि ₹{price} है।",
            f"{label} {product} amount ₹{price} hai.",
        )
    # Complete a published two-part tariff from the original body even
    # when the proposed translation omitted the ceiling. No caller parsing.
    capped = re.fullmatch(
        r"(Thereafter )?([\d.]+%) of (AMB|AQB) shortfall, maximum (?:Rs\.?|₹)\s*([\d,]+)( per month)?[.]?",
        source,
        re.IGNORECASE,
    )
    if capped and lang != "en":
        after, rate, basis, cap, monthly = capped.groups()
        return choose(
            lang,
            source,
            ("उसके बाद " if after else "")
            + f"{basis} में कमी पर {rate} शुल्क है, "
            + ("हर महीने " if monthly else "")
            + f"अधिकतम ₹{cap}।",
            ("Uske baad " if after else "")
            + f"{basis} ki kami par {rate} charge hai, "
            + ("har mahine " if monthly else "")
            + f"maximum ₹{cap}.",
        )
    if (
        not spoken
        or not local_sentence(spoken, lang)
        or DANGER.search(spoken)
        or UNSAFE.search(spoken)
    ):
        raise Rejected("language")
    if re.search(
        r"हर जगह|हमेशा|गारंटी|har jagah|hamesha|guarantee|everywhere|always|unlimited",
        spoken,
        re.IGNORECASE,
    ):
        raise Rejected("scope")
    relation(spoken, source)
    if quantities(source) != quantities(spoken):
        raise Rejected("translation quantity")
    for en, local in GUARDS:
        if re.search(en, source, re.IGNORECASE) and not re.search(
            local, spoken, re.IGNORECASE
        ):
            raise Rejected("translation qualifier")
    return spoken


TOPIC_NAMES = {
    "general": ("your question", "आपके सवाल", "aapke sawaal"),
    "restricted": ("your request", "आपके अनुरोध", "aapki request"),
    "mutual": ("mutual funds", "म्यूचुअल फ़ंड", "mutual funds"),
    "insurance": ("insurance", "बीमा", "insurance"),
    "account": ("your account", "आपके खाते", "aapke account"),
    "saving": ("savings accounts", "बचत खाते", "savings account"),
    "card": ("cards", "कार्ड", "card"),
    "locker": ("lockers", "लॉकर", "locker"),
    "loan": ("loans", "लोन", "loan"),
    "balance": ("your balance", "आपके बैलेंस", "aapke balance"),
    "deposit": ("deposits", "जमा", "deposit"),
    "dispute": ("the disputed payment", "विवादित भुगतान", "payment dispute"),
    "fraud": ("suspected fraud", "संभावित धोखाधड़ी", "possible fraud"),
    "demat": ("your demat account", "डीमैट खाते", "demat account"),
    "payment": ("payments", "भुगतान", "payment"),
    "transaction": ("transactions", "लेनदेन", "transactions"),
    "passbook": ("your passbook", "पासबुक", "passbook"),
}
for acronym in ("rtgs", "neft", "imps", "upi", "fd", "rd", "emi"):
    TOPIC_NAMES[acronym] = (acronym.upper(),) * 3

DETAILS = {
    "fee": ("charges", "शुल्क", "charges"),
    "interest": ("interest", "ब्याज", "byaaj"),
    "rate": ("rates", "दरें", "rates"),
    "penalty": ("penalties", "जुर्माना", "penalty"),
    "limit": ("limits", "सीमा", "limit"),
    "delivery charges": ("delivery charges", "डिलीवरी शुल्क", "delivery charges"),
    "maturity": ("maturity", "परिपक्वता", "maturity"),
    "reward terms": ("rewards", "रिवॉर्ड", "rewards"),
    "eligibility": ("eligibility", "पात्रता", "eligibility"),
    "nominee": ("nomination", "नामांकन", "nomination"),
    "cooling period": ("cooling period", "प्रतीक्षा अवधि", "waiting period"),
}
DETAILS["charge"] = DETAILS["fee"]


def subject(label, lang):
    name, _, feature = label.partition(" ")
    topic = choose(lang, *TOPIC_NAMES.get(name, TOPIC_NAMES["general"]))
    if feature not in DETAILS or name not in TOPIC_NAMES or name == "general":
        return topic
    detail = choose(lang, *DETAILS[feature])
    return choose(
        lang, f"{topic} {detail}", f"{topic} से जुड़े {detail}", f"{topic} ke {detail}"
    )


def topics(items, lang, team=None):
    names = list(
        dict.fromkeys(
            subject(i.topic, lang) for i in items if not team or i.team == team
        )
    )
    fallback = subject("general", lang)
    if len(names) > 1 and fallback in names:
        names.remove(fallback)
    if len(names) < 2:
        return names[0] if names else fallback
    return ", ".join(names[:-1]) + choose(lang, " and ", " और ", " aur ") + names[-1]


# Translate immutable tariff wording, never caller text. Preserve product
# names, abbreviations and every numeric token from the published cell.
TERMS = {
    "applicable as per respective state stamp act": (
        "संबंधित राज्य के स्टाम्प कानून के अनुसार",
        "state stamp law ke hisaab se",
    ),
    "as per state law": ("राज्य के कानून के अनुसार", "state law ke hisaab se"),
    "applicable as per schedule": ("शुल्क सूची के अनुसार", "schedule ke hisaab se"),
    "waived if customer has an active farm loan with au sfb": (
        "एयू में कृषि ऋण चालू होने पर माफ़",
        "AU ka farm loan active ho toh maaf",
    ),
    "for cheque/ecs/nach/autopay failure": (
        "चेक या ECS, NACH या ऑटोपे विफल होने पर",
        "cheque, ECS, NACH ya autopay fail hone par",
    ),
    "customizable card – fee as per customer selection": (
        "कार्ड में चुनी गई सुविधाओं का शुल्क अलग",
        "chuni hui services ki fee alag",
    ),
    "annual/renewal fee": ("सालाना या नवीनीकरण शुल्क", "saalana ya renewal fee"),
    "per month": ("प्रति माह", "har mahine"),
    "per annum": ("सालाना", "saalana"),
    "p.a.": ("सालाना", "saalana"),
    "per successful redemption": ("हर सफल रिडेम्प्शन पर", "har successful redemption par"),
    "of total amount due": ("कुल बकाया राशि का", "total due ka"),
    "minimum": ("न्यूनतम", "minimum"),
    "maximum": ("अधिकतम", "maximum"),
    "up to": ("अधिकतम", "zyada se zyada"),
    "upto": ("अधिकतम", "zyada se zyada"),
    "of loan amount": ("ऋण राशि का", "loan amount ka"),
    "on outstanding overdue amount": ("बकाया राशि पर", "overdue rakam par"),
    "of outstanding balance": ("बकाया राशि का", "baki rakam ka"),
    "of cash withdrawal amount": ("नकद निकासी की राशि का", "cash withdrawal ka"),
    "zero cash withdrawal fee": (
        "नकद निकासी पर कोई शुल्क नहीं",
        "cash nikaalne ki koi fee nahi",
    ),
    "whichever is higher": ("जो अधिक हो", "jo zyada ho"),
    "of overlimit amount": ("सीमा से अधिक राशि का", "limit se upar ki rakam ka"),
    "subject to minimum": ("न्यूनतम", "minimum"),
    "charged towards delivery fees": ("डिलीवरी के लिए", "delivery ke liye"),
    "one time joining fee": ("एक बार लगने वाला शुल्क", "ek baar ki joining fee"),
    "applicable taxes": ("लागू कर", "laagu tax"),
    "per cheque": ("प्रति चेक", "har cheque par"),
    "per instance": ("हर बार", "har baar"),
    "units of currency": ("मुद्रा इकाइयाँ", "currency units"),
    "in certain schemes": ("कुछ योजनाओं में", "kuch schemes mein"),
    "of balance principal": ("शेष मूलधन का", "bache principal ka"),
    "per duplicated physical statement": (
        "स्टेटमेंट की हर छपी प्रति के लिए",
        "statement ki har printed copy ke liye",
    ),
    "no fee": ("कोई शुल्क नहीं", "koi fee nahi"),
    "lifetime free card": ("जीवनभर निःशुल्क कार्ड", "lifetime free card"),
}


def tariff_text(text, lang):
    if lang == "en":
        return text
    for pattern, hi, mix in [
        (
            r"Up ?to (\d+(?:\.\d+)?%) *of loan amount",
            r"ऋण राशि का अधिकतम \1",
            r"loan amount ka maximum \1",
        ),
        (
            r"(\d+(?:\.\d+)?%) of total amount due",
            r"कुल बकाया राशि का \1",
            r"total due ka \1",
        ),
        (
            r"Not allowed before (\d+) months",
            r"\1 महीने से पहले अनुमति नहीं",
            r"\1 mahine se pehle allowed nahi",
        ),
        (r"After (\d+) months", r"\1 महीने बाद", r"\1 mahine baad"),
        (r"Between ([0-9–-]+) months", r"\1 महीने के बीच", r"\1 mahine ke beech"),
    ]:
        text = re.sub(pattern, hi if lang == "hi" else mix, text, flags=re.IGNORECASE)
    for phrase, words in TERMS.items():
        text = re.sub(
            r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])",
            words[lang == "hinglish"],
            text,
            flags=re.IGNORECASE,
        )
    return text


def spoken_claim(row, lang, line):
    if lang == "en":
        return line
    # Avoid translating a proper name as if it were a price.
    from dialogue.row_speech import values

    value = values(row, lang)["value"]
    return line.replace(value, tariff_text(value, lang))
