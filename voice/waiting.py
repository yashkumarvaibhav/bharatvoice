"""Reviewed, outcome-free chimes in the caller's chosen language."""

import re

from app.languages import REGIONAL, THANKS, WAIT

PHRASES = {
    **{
        k: dict.fromkeys(
            ("product", "verification", "transfer", "long"), (WAIT[k], THANKS[k])
        )
        for k in REGIONAL
    },
    "en": {
        "product": ("Sure, one moment.", "Let me check that for you."),
        "verification": ("Just a moment, please.", "One moment, please."),
        "transfer": ("Of course, one moment.", "Just a moment, please."),
        "long": ("Thanks for waiting.", "Just a little longer, please."),
    },
    "hi": {
        "product": ("ज़रूर, एक पल।", "मैं अभी देखती हूँ।"),
        "verification": ("कृपया एक पल रुकिए।", "बस एक क्षण।"),
        "transfer": ("जी, एक पल।", "कृपया एक पल रुकिए।"),
        "long": ("थोड़ा सा समय और दीजिए।", "इंतज़ार के लिए धन्यवाद।"),
    },
    "hinglish": {
        "product": ("Zaroor, ek second.", "Main abhi check karti hoon."),
        "verification": ("Ek second please.", "Bas ek moment."),
        "transfer": ("Ji, ek moment.", "Ek second please."),
        "long": ("Bas thoda sa samay aur.", "Wait karne ke liye thanks."),
    },
}


def context(safe):
    # Only a hint for neutral audio. No routing or policy decision is made here.
    if re.search(r"human|agent|representative|fraud|dispute|प्रतिनिधि|इंसान", safe):
        return "transfer"
    if re.search(r"\b(my|mera|meri|mere|balance|block|verify)\b|खाते में|मेरे|ब्लॉक", safe):
        return "verification"
    return "product"


def library(language):
    return tuple(dict.fromkeys(s for pair in PHRASES[language].values() for s in pair))


def select(language, kind, last):
    return next(text for text in PHRASES[language][kind] if text != last)
