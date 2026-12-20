"""Select a regional session only on first input or explicit request."""

import re

from app.languages import LEGACY, NAMES, NATIVE, REGIONAL, code, script_language

SWITCH = re.compile(
    r"\b(?:switch|speak|reply|continue|please|talk|language|in|bolo|mein)\b|বলুন|বলবেন|বলো|બોલો|કહો|ಮಾತನಾಡಿ|ಹೇಳಿ|സംസാരിക്ക|പറയൂ|बोला|सांगा|बोलिए|बात|बोलो|ਗੱਲ|ਬੋਲੋ|பேச|சொல்ல|మాట్లాడ|చెప్ప"
)
NEGATIVE = re.compile(
    r"don't|do not|never|मत |नहीं|नको|না(?: |$)|નહીં|ಬೇಡ|വേണ്ട|ਨਹੀਂ|வேண்டாம்|వద్దు"
)
# These are words, never a script heuristic for Marathi.
MARATHI = re.compile(
    r"(?<![\u0900-\u097f])(?:माझ[ाीे्]|किती|आहे|मला(?![\u0900-\u0963])|सांगा|शिल्लक|खात्यात)"
)
ALIASES = {
    "en": "ইংরেজি અંગ્રેજી ಇಂಗ್ಲಿಷ್ ഇംഗ്ലീഷ് इंग्रजी ਅੰਗਰੇਜ਼ੀ ஆங்கிலம் ఆంగ్లం अंग्रेजी",
    "hi": "হিন্দি હિન્દી ಹಿಂದಿ ഹിന്ദി हिन्दी ਹਿੰਦੀ இந்தி హిందీ",
    "bn": "bengali bangla बंगाली",
    "gu": "गुजराती",
    "kn": "कन्नड़",
    "ml": "मलयालम മലയാളത്തിൽ",
    "mr": "मराठीत",
    "pa": "पंजाबी",
    "ta": "तमिल தமிழில்",
    "te": "तेलुगु",
}


def preference(text, current, detected, first):
    q = text.casefold().strip(" .?!।")
    if not NEGATIVE.search(q):
        for lang, name in NAMES.items():
            if current in LEGACY and lang in LEGACY:
                continue
            for alias in (name.lower(), NATIVE[lang], *ALIASES.get(lang, "").split()):
                if q == alias or (alias in q and SWITCH.search(q)):
                    return lang, True
    if first and current in LEGACY:
        tag = code(detected)
        if tag in REGIONAL and (tag != "mr" or MARATHI.search(q)):
            return tag, False
        if regional := script_language(q):
            return regional, False
    return current, False


# A language-only reply is a preference, even with an ASR sentence terminator.
# Match the whole utterance so a simultaneous request still reaches dialogue.
SPOKEN_NAMES = {
    "english": "en",
    "अंग्रेजी": "en",
    "अंग्रेज़ी": "en",
    "इंग्लिश": "en",
    "hindi": "hi",
    "हिंदी": "hi",
    "हिन्दी": "hi",
    "hinglish": "hinglish",
    "हिंग्लिश": "hinglish",
}


def spoken_preference(text):
    words = re.sub(r"[\s.,!?।॥…:;，？！]+", " ", text.casefold()).strip()
    if match := re.fullmatch(
        r"(?:(?:please|switch to|speak|in|जी|हाँ|जी हाँ) )?"
        r"(\S+)(?: (?:please|ji|जी|में|में बोलिए|में बात करें|mein|mein bolo))?",
        words,
    ):
        return SPOKEN_NAMES.get(match[1])
    return None
