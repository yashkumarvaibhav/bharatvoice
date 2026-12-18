"""Call-language registry. Regional copy is machine-drafted, pending native review."""

from typing import Literal, get_args
from unicodedata import name

Language = Literal[
    "en", "hi", "hinglish", "bn", "gu", "kn", "ml", "mr", "pa", "ta", "te"
]
LANGUAGES = get_args(Language)
LEGACY, REGIONAL = LANGUAGES[:3], LANGUAGES[3:]
NAMES = dict(
    zip(
        LANGUAGES,
        [
            "English",
            "Hindi",
            "Hinglish",
            "Bengali",
            "Gujarati",
            "Kannada",
            "Malayalam",
            "Marathi",
            "Punjabi",
            "Tamil",
            "Telugu",
        ],
        strict=True,
    )
)
SCRIPTS = dict(
    zip(
        REGIONAL,
        [
            "BENGALI",
            "GUJARATI",
            "KANNADA",
            "MALAYALAM",
            "DEVANAGARI",
            "GURMUKHI",
            "TAMIL",
            "TELUGU",
        ],
        strict=True,
    )
)
NATIVE = dict(
    zip(
        LANGUAGES,
        [
            "अंग्रेज़ी",
            "हिंदी",
            "हिंग्लिश",
            "বাংলা",
            "ગુજરાતી",
            "ಕನ್ನಡ",
            "മലയാളം",
            "मराठी",
            "ਪੰਜਾਬੀ",
            "தமிழ்",
            "తెలుగు",
        ],
        strict=True,
    )
)


def column(values):
    return dict(zip(REGIONAL, values.split("|"), strict=True))


def code(tag):
    short = (tag or "").casefold().replace("_", "-").split("-")[0]
    return next((k for k, v in NAMES.items() if short == v.lower()), short)


def script_language(text):
    # Devanagari is ambiguous. Only a provider tag or explicit choice can
    # distinguish Marathi from Hindi in speech.
    for c in text:
        if c.isalpha():
            script = name(c, "").split(" ")[0]
            if script in SCRIPTS.values() and script != "DEVANAGARI":
                return next(k for k, v in SCRIPTS.items() if v == script)


AGAIN = column(
    "আবার বলবেন?|ફરી બોલશો?|ಮತ್ತೆ ಹೇಳುವಿರಾ?|വീണ്ടും പറയാമോ?|पुन्हा सांगाल का?|ਫਿਰ ਦੱਸੋਗੇ?|மீண்டும் சொல்வீர்களா?|మళ్ళీ చెబుతారా?"
)
HELP = column(
    "প্রতিনিধির জন্য ‘agent’ বলুন।|પ્રતિનિધિ માટે ‘agent’ કહો.|ಪ್ರತಿನಿಧಿಗಾಗಿ ‘agent’ ಎಂದು ಹೇಳಿ.|പ്രതിനിധിക്കായി ‘agent’ എന്ന് പറയൂ.|प्रतिनिधीसाठी ‘agent’ म्हणा.|ਪ੍ਰਤੀਨਿਧੀ ਲਈ ‘agent’ ਕਹੋ।|பிரதிநிதிக்கு ‘agent’ என்று சொல்லுங்கள்.|ప్రతినిధి కోసం ‘agent’ అని చెప్పండి."
)
WAIT = column(
    "একটু অপেক্ষা করুন।|થોડી રાહ જુઓ.|ಸ್ವಲ್ಪ ಕಾಯಿರಿ.|അൽപം കാത്തിരിക്കൂ.|थोडे थांबा.|ਥੋੜ੍ਹਾ ਉਡੀਕੋ।|சற்று காத்திருங்கள்.|కొంచెం వేచి ఉండండి."
)
THANKS = column(
    "অপেক্ষার জন্য ধন্যবাদ।|રાહ જોવા બદલ આભાર.|ಕಾದಿದ್ದಕ್ಕೆ ಧನ್ಯವಾದಗಳು.|കാത്തിരുന്നതിന് നന്ദി.|थांबल्याबद्दल धन्यवाद.|ਉਡੀਕ ਲਈ ਧੰਨਵਾਦ।|காத்திருந்ததற்கு நன்றி.|వేచి ఉన్నందుకు ధన్యవాదాలు."
)
GREET = column(
    "নমস্কার, আমি AU এর স্বয়ংক্রিয় সহকারী।|નમસ્તે, હું AU ની સ્વચાલિત સહાયક છું.|ನಮಸ್ಕಾರ, ನಾನು AU ಸ್ವಯಂಚಾಲಿತ ಸಹಾಯಕಿ.|നമസ്കാരം, ഞാൻ AU യുടെ ഓട്ടോമാറ്റിക് അസിസ്റ്റന്റാണ്.|नमस्कार, मी AU ची स्वयंचलित सहाय्यक आहे.|ਸਤ ਸ੍ਰੀ ਅਕਾਲ, ਮੈਂ AU ਦੀ ਸਵੈਚਾਲਿਤ ਸਹਾਇਕ ਹਾਂ।|வணக்கம், நான் AU தானியங்கி உதவியாளர்.|నమస్కారం, నేను AU ఆటోమేటిక్ సహాయకురాలిని."
)
RUPEE = column("টাকা|રૂપિયા|ರೂಪಾಯಿ|രൂപ|रुपये|ਰੁਪਏ|ரூபாய்|రూపాయలు")
UNSUPPORTED = (
    "Sorry, could we continue in English or Hindi? क्या हम हिंदी या अंग्रेज़ी में बात करें?"
)
