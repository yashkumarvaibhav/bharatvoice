"""Standalone call preferences. Regional cues and confirmations are machine-drafted."""

from contextvars import ContextVar
from unicodedata import normalize

# Shared engines must never retain a caller's settings.
slow_voice = ContextVar("slow_voice", default=False)


def speed(language):
    if not slow_voice.get():
        return {}
    return {"speed": 0.85 if language == "hinglish" else 0.8}


# Enable cues, reset cues, enabled and reset acknowledgements.
SLOW = {
    "en": (
        "please speak slowly|speak slowly|speak more slowly|slow down|please slow down|speak slower",
        "normal speed|speak normally|normal speed please",
        "I'll speak more slowly.",
        "I'll speak at normal speed.",
    ),
    "hi": (
        "थोड़ा धीरे बोलिए|धीरे बोलिए|धीरे बोलिये|धीरे बोलो|कृपया धीरे बोलिए",
        "सामान्य गति से बोलिए|नॉर्मल स्पीड|सामान्य गति",
        "मैं धीरे बोलूँगी।",
        "अब मैं सामान्य गति से बोलूँगी।",
    ),
    "hinglish": (
        "dheere boliye|dhire boliye|thoda dheere boliye|slow karke bolo|dheere bolo",
        "theek hai normal bolo|normal bolo|theek hai normal boliye",
        "Main dheere bolungi.",
        "Ab main normal speed par bolungi.",
    ),
    "bn": (
        "ধীরে বলুন|একটু ধীরে বলুন|আস্তে বলুন",
        "স্বাভাবিক গতিতে বলুন",
        "আমি ধীরে বলব।",
        "আমি স্বাভাবিক গতিতে বলব।",
    ),
    "gu": (
        "ધીમે બોલો|થોડું ધીમે બોલો",
        "સામાન્ય ગતિએ બોલો",
        "હું ધીમે બોલીશ.",
        "હું સામાન્ય ગતિએ બોલીશ.",
    ),
    "kn": (
        "ನಿಧಾನವಾಗಿ ಮಾತನಾಡಿ|ನಿಧಾನವಾಗಿ ಹೇಳಿ",
        "ಸಾಮಾನ್ಯ ವೇಗದಲ್ಲಿ ಮಾತನಾಡಿ",
        "ನಾನು ನಿಧಾನವಾಗಿ ಮಾತನಾಡುತ್ತೇನೆ.",
        "ನಾನು ಸಾಮಾನ್ಯ ವೇಗದಲ್ಲಿ ಮಾತನಾಡುತ್ತೇನೆ.",
    ),
    "ml": (
        "പതുക്കെ സംസാരിക്കൂ|പതുക്കെ പറയൂ",
        "സാധാരണ വേഗത്തിൽ സംസാരിക്കൂ",
        "ഞാൻ പതുക്കെ സംസാരിക്കാം.",
        "ഞാൻ സാധാരണ വേഗത്തിൽ സംസാരിക്കാം.",
    ),
    "mr": (
        "हळू बोला|थोडं हळू बोला|सावकाश बोला",
        "नेहमीच्या वेगाने बोला",
        "मी हळू बोलेन.",
        "मी नेहमीच्या वेगाने बोलेन.",
    ),
    "pa": (
        "ਹੌਲੀ ਬੋਲੋ|ਥੋੜ੍ਹਾ ਹੌਲੀ ਬੋਲੋ",
        "ਆਮ ਰਫ਼ਤਾਰ ਨਾਲ ਬੋਲੋ",
        "ਮੈਂ ਹੌਲੀ ਬੋਲਾਂਗੀ।",
        "ਮੈਂ ਆਮ ਰਫ਼ਤਾਰ ਨਾਲ ਬੋਲਾਂਗੀ।",
    ),
    "ta": (
        "மெதுவாக பேசுங்கள்|மெதுவாகப் பேசுங்கள்|மெதுவாக சொல்லுங்கள்",
        "வழக்கமான வேகத்தில் பேசுங்கள்",
        "நான் மெதுவாகப் பேசுகிறேன்.",
        "நான் வழக்கமான வேகத்தில் பேசுகிறேன்.",
    ),
    "te": (
        "నెమ్మదిగా మాట్లాడండి|మెల్లగా మాట్లాడండి",
        "మామూలు వేగంతో మాట్లాడండి",
        "నేను నెమ్మదిగా మాట్లాడతాను.",
        "నేను మామూలు వేగంతో మాట్లాడతాను.",
    ),
}


def clean(text):
    return " ".join(
        normalize("NFC", text).casefold().replace(",", " ").strip(" .!?।").split()
    )


def match(text, table):
    cue = clean(text)
    for lang, (on, off, _, _) in table.items():
        for enabled, variants in ((True, on), (False, off)):
            if cue in normalize("NFC", variants).split("|"):
                return lang, enabled
    return None
