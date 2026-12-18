"""One explicitly requested debit change or no change. Control owns the actual state."""

import re

from dialogue.answers import say

CHANNELS = {
    "ECOM": r"\b(?:e-?com(?:merce)?|online|internet)\b|ऑनलाइन|इंटरनेट",
    "ATM": r"\ba[ .-]*t[ .-]*m\b|एटीएम",
    "POS": r"\bpos\b|point of sale|पीओएस",
}
OFF = r"\b(?:disable|deactivate|off|band|stop)\b|बंद"
ON = r"\b(?:enable|activate|(?:turn|switch) on|chalu|chaalu)\b|चालू"
NEG = r"\b(?:never|no|not|don.t|nahi|nahin|mat|wait|cancel|ruko)\b|नहीं|मत |रुक|रद्द"
UNSUPPORTED = r"credit|क्रेडिट|international|domestic|contactless|tap to pay|विदेश|and (?:pay|transfer)"
REPEAT = r"\b(?:repeat(?: that)?|what did you do|say that again|dobara batao|phir se batao)\b|फिर से बता|दोहराइ"


def channel_change(q, proposal):
    """Return action and protected channels, or a safe route."""
    channels = {c for c, p in CHANNELS.items() if re.search(p, q)}
    if not channels:
        return None
    if re.search(
        r"before you|पहले बता|currently|status|are .*disabled|बंद हैं|is .*enabled", q
    ):
        return ("read", "")
    # Remove whole keep clauses before looking for polarity.
    rest = re.sub(r"\bon(?=\s+(?:my |the |this )?(?:debit |credit )?card)", " ", q)
    kept = set()
    for c, p in CHANNELS.items():
        pattern = rf"(?:\b(?:keep|leave)\s+(?:the )?(?:{p})(?: withdrawals| payments)?(?: on| off| active| enabled| unchanged| alone)?|(?:{p})[^,।]{{0,28}}?(?:rehne|rahne|रहने|unchanged|alone))"
        rest, count = re.subn(pattern, " ", rest)
        if count:
            kept.add(c)
    rest = re.sub(r"\bon(?=\s*(?:please)?[?.! ]*$)", "enable", rest)
    if not re.search(OFF + "|" + ON, rest):
        if re.search("enabled|disabled", q) and re.search(UNSUPPORTED, q):
            return ("handoff", "")
        return None
    if re.search(UNSUPPORTED + "|block|ब्लॉक", q):
        return ("handoff", "")
    if (
        kept
        and re.search(r"nahi[, ]", rest)
        and re.search(ON + "|" + OFF, rest.split("nahi")[-1])
    ):
        rest = rest.split("nahi")[-1]
    if re.search(NEG, rest):
        return ("cancel", "")
    if len(channels - kept) != 1:
        return ("handoff", "")
    channel = next(iter(channels - kept)).lower()
    enable = bool(re.search(ON, rest))
    if enable == bool(re.search(OFF, rest)):
        return ("handoff", "")
    action = ("enable_" if enable else "disable_") + channel
    if proposal and (
        proposal.polarity in {"cancel", "read_only"}
        or proposal.action
        and proposal.action != action
        or proposal.keep
        and set(proposal.keep.split(",")) != kept
    ):
        return ("handoff", "")
    return action, ",".join(sorted(kept))


def describe(lang, action, label, *, applied=False):
    if action == "unblock":
        if applied:
            return say(
                lang,
                "applied",
                f"Temporary block removed from debit card {label}.",
                f"डेबिट कार्ड {label} की अस्थायी रोक हट गई है।",
                f"Debit card {label} ka temporary block hat gaya.",
            )
        return say(
            lang,
            "confirm",
            f"Remove the temporary block on debit card {label}? Saved switches will apply. Confirm on keypad.",
            f"डेबिट कार्ड {label} की अस्थायी रोक हटाएँ? पुरानी सेटिंग लागू होगी। कीपैड से पुष्टि करें।",
            f"Debit card {label} ka temporary block hataun? Saved settings lagengi. Keypad par confirm kijiye.",
        )
    name, hindi, en, hi, mix = switch_terms(action)
    if applied:
        return say(
            lang,
            "applied",
            f"Debit card {label}. The {name} setting is now {en}.",
            f"डेबिट कार्ड {label} पर {hindi} की सेटिंग अब {hi} है।",
            f"Debit card {label} par {name} ki setting ab {mix} hai.",
        )
    opening = switch_question(lang, action)
    return say(
        lang,
        "confirm",
        f"{opening} This is for debit card {label}. Other settings stay unchanged. Confirm on keypad.",
        f"{opening} यह डेबिट कार्ड {label} के लिए है। बाकी सेटिंग नहीं बदलेंगी। कीपैड से पुष्टि करें।",
        f"{opening} Yeh debit card {label} ke liye hai. Baaki settings same rahengi. Keypad par confirm kijiye.",
    )


def switch_terms(action):
    verb, channel = action.split("_")
    name = {"ecom": "online payments", "pos": "POS payments", "atm": "ATM withdrawals"}[
        channel
    ]
    hindi = {"ecom": "ऑनलाइन भुगतान", "pos": "POS भुगतान", "atm": "एटीएम निकासी"}[channel]
    en, hi, mix = ("on", "चालू", "chalu") if verb == "enable" else ("off", "बंद", "band")
    return name, hindi, en, hi, mix


def switch_question(lang, action):
    """Static question only. The masked target and outcome are always dynamic."""
    name, hindi, en, hi, mix = switch_terms(action)
    return {
        "en": f"Turn {en} only {name}?",
        "hi": f"सिर्फ़ {hindi} {hi} करें?",
        "hinglish": f"Sirf {name} {mix} karun?",
    }[lang]
