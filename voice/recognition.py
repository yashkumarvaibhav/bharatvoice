"""Decide whether a final is usable before passing it to the SIMULATED call."""

import math
import re
import unicodedata

from app.languages import AGAIN, HELP, LANGUAGES, SCRIPTS
from app.languages import code as normal_code
from dialogue.languages import spoken_ordinal, spoken_preference

RETRY = {
    **AGAIN,
    "en": "Sorry, I didn't catch that. Could you say it again?",
    "hi": "माफ़ कीजिए, मैं ठीक से सुन नहीं पाई। क्या आप दोबारा बोल सकते हैं?",
    "hinglish": "Sorry, main theek se sun nahi paayi. Kya aap dobara bol sakte hain?",
}
PERSON = {
    **HELP,
    "en": "You can say ‘agent’ to speak to a person, or try again.",
    "hi": "किसी प्रतिनिधि से बात करने के लिए ‘प्रतिनिधि’ कहें या दोबारा कोशिश करें।",
    "hinglish": "Kisi se baat karne ke liye ‘agent’ boliye, ya dobara try kijiye.",
}

# A conservative starting point, not a calibrated probability of correctness.
MIN_CONFIDENCE = 0.60
SHORT = frozenset(
    """yes yeah yep no nope ok okay ha haa han haan haanji nahi nahin na ji jee
    हाँ हां हा जी नहीं नही ना ठीक stop wait bas ruko बस रुको रुकिए मत रद्द
    hi fd rd cc do ek एक दो agent प्रतिनिधि""".split()  # noqa: SIM905 - grouped multilingual vocabulary
) | {"ji haan", "haan ji", "जी हाँ", "जी हां", "हाँ जी", "हां जी", "ठीक है"}
FILLER = re.compile(
    r"(?:u+h*m*|a+h+|e+r+m*|e+h+|h*m+|h+u+m+|huh|"
    r"background|noise|static|silence|music|inaudible|unintelligible|blank|audio|"
    r"cough|coughing|breathing|laughter|applause|"
    r"अ+|आ+|उ+|उम(?:्म)*|हम(?:्म)+|हूँ|हूं|हं|अं+|उं+|शोर|संगीत)"
)


def confidence(event):
    """Use a final score if present, or the geometric mean of token probabilities."""
    score = event.get("confidence")
    if type(score) in (float, int) and 0 <= score <= 1:
        return score
    values = []
    for item in event.get("logprobs") or ():
        value = item.get("logprob") if isinstance(item, dict) else item
        if type(value) in (float, int) and math.isfinite(value) and value <= 0:
            values.append(value)
    return math.exp(sum(values) / len(values)) if values else None


def unsupported(code):
    return normal_code(code) not in (*LANGUAGES, "", "und", "unknown", "auto", "indic")


def retry_reason(final, voiced_frames, *, accepting=False):
    """Return only a closed audit category. One voiced frame is 100 ms."""
    text = unicodedata.normalize("NFKC", final.text).casefold().strip()
    if not text:
        return "empty"
    # A truncated decoder token can leave a plausible fragment or number.
    if "\ufffd" in text:
        return "noise"
    # Preserve Devanagari combining marks. Python's \w splits vowel signs.
    words = "".join(
        c if c.isalnum() or unicodedata.category(c).startswith("M") else " "
        for c in text
    ).split()
    if not any(c.isalnum() for c in text) or all(FILLER.fullmatch(w) for w in words):
        return "noise"
    # The short-answer exception must never authorise a transfer on a
    # low-confidence final. A refusal remains safe to act on.
    score = getattr(final, "confidence", None)
    if accepting and score is not None and score < MIN_CONFIDENCE:
        return "low_confidence"
    if " ".join(words) in SHORT or spoken_preference(text) or spoken_ordinal(text):
        return None
    # All three modes accept code switching, Roman Hindi and banking terms.
    if unsupported(final.language) or any(
        c.isalpha()
        and not unicodedata.name(c, "").startswith(
            ("LATIN ", "DEVANAGARI ", *[s + " " for s in SCRIPTS.values()])
        )
        for c in text
    ):
        return "language"
    if score is not None:
        return "low_confidence" if score < MIN_CONFIDENCE else None
    if voiced_frames >= 10 and len("".join(words)) <= 2:
        return "too_short"
    return None
