"""Regional quantities. Convert complete tokens only. Never infer a missing coefficient."""

import re
import unicodedata
from functools import cache

from app.languages import RUPEE, column
from dialogue.answers import Reply

# Units, teens, tens, scales, then singular and inflected duration words.
WORDS = column(
    "শূন্য এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ এগারো বারো তেরো চৌদ্দ পনেরো ষোলো সতেরো আঠারো উনিশ বিশ ত্রিশ চল্লিশ পঞ্চাশ ষাট সত্তর আশি নব্বই শত হাজার লাখ কোটি দিন মাস বছর|"
    "શૂન્ય એક બે ત્રણ ચાર પાંચ છ સાત આઠ નવ દસ અગિયાર બાર તેર ચૌદ પંદર સોળ સત્તર અઢાર ઓગણીસ વીસ ત્રીસ ચાલીસ પચાસ સાઠ સિત્તેર એંસી નેવું સો હજાર લાખ કરોડ દિવસ મહિનો વર્ષ|"
    "ಸೊನ್ನೆ ಒಂದು ಎರಡು ಮೂರು ನಾಲ್ಕು ಐದು ಆರು ಏಳು ಎಂಟು ಒಂಬತ್ತು ಹತ್ತು ಹನ್ನೊಂದು ಹನ್ನೆರಡು ಹದಿಮೂರು ಹದಿನಾಲ್ಕು ಹದಿನೈದು ಹದಿನಾರು ಹದಿನೇಳು ಹದಿನೆಂಟು ಹತ್ತೊಂಬತ್ತು ಇಪ್ಪತ್ತು ಮೂವತ್ತು ನಲವತ್ತು ಐವತ್ತು ಅರವತ್ತು ಎಪ್ಪತ್ತು ಎಂಬತ್ತು ತೊಂಬತ್ತು ನೂರು ಸಾವಿರ ಲಕ್ಷ ಕೋಟಿ ದಿನ ತಿಂಗಳು ವರ್ಷ|"
    "പൂജ്യം ഒന്ന് രണ്ട് മൂന്ന് നാല് അഞ്ച് ആറ് ഏഴ് എട്ട് ഒമ്പത് പത്ത് പതിനൊന്ന് പന്ത്രണ്ട് പതിമൂന്ന് പതിനാല് പതിനഞ്ച് പതിനാറ് പതിനേഴ് പതിനെട്ട് പത്തൊമ്പത് ഇരുപത് മുപ്പത് നാൽപ്പത് അമ്പത് അറുപത് എഴുപത് എൺപത് തൊണ്ണൂറ് നൂറ് ആയിരം ലക്ഷം കോടി ദിവസം മാസം വർഷം|"
    "शून्य एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा बारा तेरा चौदा पंधरा सोळा सतरा अठरा एकोणीस वीस तीस चाळीस पन्नास साठ सत्तर ऐंशी नव्वद शंभर हजार लाख कोटी दिवस महिना वर्ष|"
    "ਸਿਫ਼ਰ ਇੱਕ ਦੋ ਤਿੰਨ ਚਾਰ ਪੰਜ ਛੇ ਸੱਤ ਅੱਠ ਨੌਂ ਦਸ ਗਿਆਰਾਂ ਬਾਰਾਂ ਤੇਰਾਂ ਚੌਦਾਂ ਪੰਦਰਾਂ ਸੋਲਾਂ ਸਤਾਰਾਂ ਅਠਾਰਾਂ ਉੱਨੀ ਵੀਹ ਤੀਹ ਚਾਲੀ ਪੰਜਾਹ ਸੱਠ ਸੱਤਰ ਅੱਸੀ ਨੱਬੇ ਸੌ ਹਜ਼ਾਰ ਲੱਖ ਕਰੋੜ ਦਿਨ ਮਹੀਨਾ ਸਾਲ|"
    "பூஜ்ஜியம் ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது பத்து பதினொன்று பன்னிரண்டு பதின்மூன்று பதினான்கு பதினைந்து பதினாறு பதினேழு பதினெட்டு பத்தொன்பது இருபது முப்பது நாற்பது ஐம்பது அறுபது எழுபது எண்பது தொண்ணூறு நூறு ஆயிரம் லட்சம் கோடி நாள் மாதம் ஆண்டு|"
    "సున్నా ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది పదకొండు పన్నెండు పదమూడు పద్నాలుగు పదిహేను పదహారు పదిహేడు పద్దెనిమిది పంతొమ్మిది ఇరవై ముప్పై నలభై యాభై అరవై డెబ్బై ఎనభై తొంభై వంద వెయ్యి లక్ష కోటి రోజు నెల సంవత్సరం"
)
KEYS = (
    *map(str, range(20)),
    *map(str, range(20, 100, 10)),
    "hundred",
    "thousand",
    "lakh",
    "crore",
    "day",
    "month",
    "year",
)
FORMS = {
    "1": ["একটি", "ಒಂದು", "ഒരു", "ਇਕ", "ஒரு", "ஓர்", "ఒక"],
    "2": ["দু", "രണ്ട്", "രണ്ടു", "இரு"],
    "5": ["അഞ്ചു"],
    "6": ["ছয়"],
    "9": ["নয়"],
    "hundred": ["শো", "शे", "നൂറു", "నూరు"],
    "thousand": ["হাজার", "ಸಾವಿರದ", "ആയിരം", "ஆயிரம்", "వేల", "వేలు", "ਹਜਾਰ"],
    "lakh": [
        "লক্ষ",
        "ಲಕ್ಷದ",
        "ലക്ഷങ്ങൾ",
        "लाखों",
        "இலட்சம்",
        "லட்ச",
        "லட்சங்கள்",
        "లక్షలు",
        "లక్షల",
    ],
    "crore": ["কোটি", "కోట్ల", "కోట్లు", "கோடிகள்"],
    "day": [
        "দিনের",
        "દિવસો",
        "દિવસની",
        "ದಿನಗಳು",
        "ದಿನದ",
        "ದಿನಗಳ",
        "ദിവസങ്ങൾ",
        "ദിവസത്തെ",
        "दिवसांचे",
        "दिवसांसाठी",
        "ਦਿਨਾਂ",
        "நாட்கள்",
        "நாட்களுக்கு",
        "రోజుల",
        "రోజులు",
    ],
    "month": [
        "মাসের",
        "મહિના",
        "મહિનાની",
        "ತಿಂಗಳ",
        "ತಿಂಗಳುಗಳು",
        "മാസങ്ങൾ",
        "മാസത്തെ",
        "महिने",
        "महिन्यांसाठी",
        "महिन्यांचा",
        "ਮਹੀਨੇ",
        "ਮਹੀਨਿਆਂ",
        "மாதங்கள்",
        "மாதங்களுக்கு",
        "నెలలు",
        "నెలల",
    ],
    "year": [
        "বছরের",
        "વર્ષો",
        "વર્ષના",
        "ವರ್ಷದ",
        "ವರ್ಷಗಳು",
        "വർഷത്തെ",
        "വർഷങ്ങൾ",
        "वर्षे",
        "वर्षांचा",
        "वर्षांसाठी",
        "ਸਾਲਾਂ",
        "ஆண்டுகள்",
        "ஆண்டுகளுக்கு",
        "வருடம்",
        "வருடங்கள்",
        "సంవత్సరాలు",
        "సంవత్సరాల",
    ],
}
YES = column("হ্যাঁ|હા|ಹೌದು|അതെ|हो|ਹਾਂ|ஆம்|అవును")
NO = column("না|ના|ಇಲ್ಲ|ഇല്ല|नाही|ਨਹੀਂ|இல்லை|కాదు")
ASK = column(
    "সংখ্যাটি অঙ্কে বলুন।|કૃપા કરીને અંકોમાં કહો.|ದಯವಿಟ್ಟು ಅಂಕೆಗಳಲ್ಲಿ ಹೇಳಿ.|അക്കങ്ങളിൽ പറയൂ.|कृपया अंकांत सांगा.|ਅੰਕਾਂ ਵਿੱਚ ਦੱਸੋ।|எண்களாகச் சொல்லுங்கள்.|అంకెల్లో చెప్పండి."
)
RIGHT = column("ঠিক তো?|સાચું છે?|ಸರಿಯೇ?|ശരിയാണോ?|बरोबर आहे का?|ਠੀਕ ਹੈ?|சரியா?|సరేనా?")
SECRET = re.compile(
    "পিন|পাসওয়ার্ড|ওটিপি|সিভিভি|પિન|પાસવર્ડ|ઓટીપી|સીવીવી|ಪಿನ್|ಪಾಸ್ವರ್ಡ್|ಒಟಿಪಿ|ಸಿವಿವಿ|പിൻ|പാസ്‌വേഡ്|ഒടിപി|സിവിവി|पिन|पासवर्ड|ओटीपी|सीव्हीव्ही|ਪਿੰਨ|ਪਾਸਵਰਡ|ਓਟੀਪੀ|ਸੀਵੀਵੀ|பின் எண்|கடவுச்சொல்|ஓடிபி|சிவிவி|పిన్|పాస్వర్డ్|ఓటీపీ|సీవీవీ"
)
FRACTION = re.compile(
    "সাড়ে|সাড়ে|আড়াই|দেড়|સાડા|અઢી|દોઢ|ಅರ್ಧ|ಎರಡೂವರೆ|ഒന്നര|രണ്ടര|അര |साडे|अडीच|दीड|सव्वा|ਢਾਈ|ਸਾਢੇ|ஒன்றரை|இரண்டரை|அரை|రెండున్నర|ఒకటిన్నర|అర |half|quarter"
)
SCALE = {"hundred": 100, "thousand": 1000, "lakh": 100000, "crore": 10000000}
UNITS = {"day", "month", "year", *SCALE}


def digits(text):
    return "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


@cache
def mapping(lang):
    out = {word: k for k, words in FORMS.items() for word in words}
    out.update(zip(WORDS[lang].split(), KEYS, strict=True))
    out[RUPEE[lang]] = "rupees"
    return {unicodedata.normalize("NFKC", k): v for k, v in out.items()}


def normalize(text, lang):
    words = mapping(lang)
    q = unicodedata.normalize("NFKC", digits(text)).casefold()
    # Bengali দিন also means "please give" in a verb phrase.
    if lang == "bn":
        q = re.sub(r"করে দিন(?=[।.!? ]|$)", "করুন", q)
    # Frequency is not a missing duration coefficient.
    q = re.sub(
        r"(?:প্রতি|દર|ಪ್ರತಿ|എല്ലാ|दर|ਹਰ|ஒவ்வொரு|ప్రతి)\s+(?:মাসে|મહિને|ತಿಂಗಳು|മാസവും|महिन्याला|ਮਹੀਨੇ|மாதமும்|నెలా)(?![\u0900-\u0dff])",
        "monthly",
        q,
    )
    return re.sub(
        r"[\u0900-\u0963\u0970-\u0dff]+",
        lambda m: words.get(m[0], m[0]),
        q,
    )


def figures(q):
    return re.findall(
        r"(?<![\d.])(?:₹\s*)?\d+(?:,\d+)*(?:\.\d+)?(?:\s+(?:hundred|thousand|lakh|crore|day|month|year|rupees))?",
        q,
    )


class Numbers:
    """Never use speech assent for control. Only resolve a pending quantity."""

    def __init__(self):
        self.pending = None
        self.retry = False

    def hear(self, text, lang, *, speech=False, confidence=None):
        from dialogue.session import redact

        raw = text.strip(" ?.।!").casefold()
        pending, self.pending = self.pending, None
        if pending and raw in (YES[lang], "yes"):
            return pending, None
        if pending and raw in (NO[lang], "no"):
            self.retry = True
            return "", Reply(lang, "clarify", ASK[lang])
        q = normalize(text, lang)
        if (
            SECRET.search(re.sub(r"\s", "", text))
            or SECRET.search(text)
            or not redact(q)
            or redact(q) != q.strip()
            or re.search(r"(?:\b\d[ ,.-]+){3}\d", q)
        ):
            return "[redacted]", None
        values = figures(q)
        ambiguous = FRACTION.search(raw) or re.search(r"\d\s+\d|\d+\.\d+\.", q)
        for m in re.finditer(r"\b(?:hundred|thousand|lakh|crore|day|month|year)\b", q):
            if not re.search(r"\d\s*$", q[: m.start()]):
                ambiguous = True
        if ambiguous:
            self.retry = True
            return "", Reply(lang, "clarify", ASK[lang])
        if not values:
            self.retry = False
        if values and (
            self.retry or speech and (confidence is None or confidence < 0.85)
        ):
            self.retry = False
            self.pending = redact(q)
            display = ", ".join(values)
            for key, native in zip(KEYS, WORDS[lang].split(), strict=True):
                if key in UNITS:
                    display = display.replace(key, native)
            return "", Reply(
                lang,
                "clarify",
                display.replace("rupees", RUPEE[lang]) + " " + RIGHT[lang],
            )
        return q, None
