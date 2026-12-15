"""Canonical search cues for public terms only. Never rewrite a banking action."""

import re
import unicodedata

# Whole phrases, including combining marks. Preserve unknown words for coverage.
FORMS = {
    "fd": r"f[. ]+d\.?|एफ[. ]*डी|एफ़[. ]*डी|फिक्स्ड? डिपॉ[जज़]+िट|फिक्स्ड? डिपोजिट|फिक्स डिपॉजिट|मियादी जमा|सावधि जमा|term deposit|fixed deposits?",
    "savings": r"सेविंग्स?|saving|bachat|बचत",
    "account": r"खाता|खाते|खातों|अकाउंट|kha?ata|kha?ate|a/c",
    "interest": r"ब्याज|ब्याज़|ब्याजदर|इंटरेस्ट|bya+a?j|bya+z|byaj|yield",
    "rate": r"दरें?|दर|रेट|दरों|dar",
    "minimum": r"मिनिमम|न्यूनतम|कम से कम|kam se kam|min",
    "balance": r"बैलेंस|बैलन्स",
    "zero": r"ज़ीरो|जीरो|शून्य",
    "digital": r"डिजिटल",
    "royale": r"रॉयल|रॉयल[े्]|royal",
    "value": r"वैल्यू",
    "platinum": r"प्लैटिनम|प्लेटिनम",
    "nre": r"एन ?आर ?ई|n[. ]+r[. ]+e",
    "nro": r"एन ?आर ?ओ|n[. ]+r[. ]+o",
    "senior": r"वरिष्ठ|सीनियर|seniors",
    "citizen": r"सिटिजन|सिटीज़न|नागरिक|citizens",
    "regular": r"सामान्य|रेगुलर|ordinary|non[- ]senior|normal",
    "domestic": r"घरेलू|डोमेस्टिक|resident",
    "callable": r"कॉलेबल|कॉलएबल",
    "personal loan": r"पर्सनल (?:लोन|ऋण)|व्यक्तिगत ऋण|personal लोन|पर्सनल loan",
    "processing": r"प्रोसेसिंग|प्रोसेस|process",
    "fee": r"फीस|फ़ीस|शुल्क|फी|fees",
    "charges": r"चार्ज(?:ेस)?|charge",
    "overdraft": r"ओवरड्राफ्ट|ओवरड्राफ़्ट|od|ओडी",
    "penalty": r"पेनल्टी|जुर्माना|fine",
    "lounge": r"लाउंज|lounges",
    "airport": r"एयरपोर्ट|हवाई अड्डे",
    "debit": r"डेबिट",
    "credit": r"क्रेडिट",
    "card": r"कार्ड",
    "compare": r"तुलना|अंतर|अन्तर|फर्क|फ़र्क|farak|fark|antar|differ|difference|vs\.?|versus",
    "lakh": r"लाख|laakhs?|lakhs?|lacs?",
    "crore": r"करोड़|करोड|crores?|cr|karo+[dr]",
    "rupees": r"रुपय[ेा]|रुपए|rupaye|rupee",
    "thousand": r"हज़?ार|haza+r|hajaar",
    "month": r"महीन[ेा]|महीनों|माह|mahi+ne|mahi+na|mahino[n]?|months?|mos?",
    "year": r"वर्ष|साल|saa+l|sal|years?|yrs?",
}
PATTERN = re.compile(
    r"(?<![\wऀ-ॣ])(?:"
    + "|".join(f"(?P<t{i}>{v})" for i, v in enumerate(FORMS.values()))
    + r")(?![\wऀ-ॣ])"
)
CANONICAL = tuple(FORMS)
COUNTS = {
    "चार": 4,
    "पाँच": 5,
    "पांच": 5,
    "छः": 6,
    "सात": 7,
    "आठ": 8,
    "नौ": 9,
    "दस": 10,
    "ग्यारह": 11,
    "तेरह": 13,
    "चौदह": 14,
    "पंद्रह": 15,
    "अठारह": 18,
    "चौबीस": 24,
    "तीस": 30,
    "छत्तीस": 36,
    "chaar": 4,
    "char": 4,
    "paanch": 5,
    "panch": 5,
    "che": 6,
    "saat": 7,
    "aath": 8,
    "nau": 9,
    "das": 10,
    "baarah": 12,
    "pandrah": 15,
    "atharah": 18,
    "athara": 18,
    "chaubis": 24,
    "chaubees": 24,
    "fifteen": 15,
    "eighteen": 18,
    "twenty four": 24,
    "thirty six": 36,
}


def normalise(text):
    q = unicodedata.normalize("NFKC", text).casefold()
    q = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in q)
    q = re.sub(r"(?<=\d)(?=[a-zऀ-ॣ])|(?<=\w)-(?=[a-z])", " ", q)
    q = PATTERN.sub(lambda m: CANONICAL[int(m.lastgroup[1:])], q)
    q = re.sub(r"(?<!\w)(?:सवा|sawaa?|savaa?) year(?!\w)", "15 month", q)
    q = re.sub(
        r"(?<!\w)(?:डेढ़|डेढ|dedh|derh|dedhh|one and a half) year(?!\w)", "18 month", q
    )
    q = re.sub(r"(?<!\w)(?:ढाई|dhai|two and a half) year(?!\w)", "30 month", q)
    q = re.sub(
        r"(?<!\w)(?:"
        + "|".join(COUNTS)
        + r")(?= (?:month|year|lakh|crore|thousand)\b)",
        lambda m: str(COUNTS[m[0]]),
        q,
    )
    return q
