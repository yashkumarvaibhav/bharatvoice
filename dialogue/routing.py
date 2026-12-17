"""Local boundaries for the whole-KB writer. No customer results enter these rules."""

import re

from dialogue.answers import say
from dialogue.teams import ACCOUNTS, team

POLICY = re.compile(
    r"\b(?:penalt(?:y|ies)|charges?|fees?|tariffs?|polic(?:y|ies)|waivers?|eligib\w*|criteria|minimum balance|cheque returns?)\b|शुल्क|जुर्माना|पेनल्टी|फीस|पात्रता"
)
ELIGIBILITY = re.compile(
    r"\b(?:eligib\w*|qualif\w*|can (?:he|she|they|my .{1,20}) (?:get|open|apply|have)|age (?:limit|criteria)|apply for|mil sak\w*|khol sak\w*)\b|पात्र|योग्य|खुलवा|मिल सक|खोल सक"
)
ACCOUNT_DATA = re.compile(
    r"\b(?:outstanding|debited|deducted|billed|was charged|was i charged|did i pay|last month|pichhl[ae] mahine|existing|statement|history|actual balance|account balance|balance in|transactions?|last four|ending)\b|पिछले महीने|बकाया|कटे|कटा|आखिरी|लेनदेन"
)
REFERENCE = re.compile(
    r"\b(?:same(?!-)|both|either|those|instead|reverse|opposite|direction|again|version|variant|plus|these|that one|other one|in that case|what about|how about|then|dono|wahi|uska|uski|phir)\b|दोनों|वही|उसमें|उसका|बदले|कर दें|की जगह"
)


def public_scope(q):
    return prospective_charge(q) or bool(
        (POLICY.search(q) or ELIGIBILITY.search(q)) and not ACCOUNT_DATA.search(q)
    )


def public_followup(q, history):
    if (
        not history
        or not history[-1][1]
        or re.search(r"keypad|कीपैड", history[-1][1], re.IGNORECASE)
    ):
        return False
    # A short fragment after a public exchange carries the previous subject.
    # Longer independent multipart requests may introduce genuine new gaps.
    if REFERENCE.search(q):
        return True
    family = team(q)
    previous = resolve_team(history[-1][0], history[-1:])
    if family != "General" and family != previous:
        return False
    return len(q.split()) <= 12


def resolve_team(question, history=(), suggestion=None, *, holding=""):
    """Only local topic evidence and caller context can select a destination."""
    direct = team(question)
    if direct in {"Fraud", "Disputes"}:
        return direct
    if (
        holding == "saving"
        and re.search(r"\bdebit(?:s|ed)?\b|डेबिट|कटौती", question)
        and not re.search(r"card|कार्ड|upi|imps|neft|rtgs", question)
    ):
        return ACCOUNTS
    if direct != "General":
        return direct
    if holding and re.search(
        r"\b(?:that|its?|same|this|us[ie]|woh|those)\b|उसी|उस|इस", question
    ):
        return {
            "saving": ACCOUNTS,
            "fd": ACCOUNTS,
            "loan": "Loans",
            "debit": "Cards",
            "credit": "Cards",
        }.get(holding, "General")
    frame = getattr(history, "frame", {})
    families = {team(p) for p in frame.get("products", [])} - {"General"}
    if len(families) == 1:
        return families.pop()
    for caller, _ in reversed(history):
        if (target := team(caller)) != "General":
            return target
    return "General"


def clarify(lang, followup=False):
    if followup:
        return say(
            lang,
            "clarify",
            "Which detail should I change from the previous example?",
            "पिछले उदाहरण में कौन सी बात बदलूँ?",
            "Pichhle example mein kya badalna hai?",
        )
    return say(
        lang,
        "clarify",
        "Which product or service would you like me to check?",
        "आप किस प्रोडक्ट या सेवा के बारे में जानना चाहते हैं?",
        "Aap kis product ya service ke baare mein pooch rahe hain?",
    )


PUBLIC_REFERENCE = re.compile(
    r"\b(?:its?|that (?:one|card|account|product)|this (?:one|card)|us(?:i)? card|uska|uski|uske|us par|is par)\b|उसका|उसकी|उसके|उस कार्ड|उस पर|इस कार्ड"
)


def public_reference(q, frame):
    from dialogue.questions import ACTION, PRIVATE
    from dialogue.rewrite import product_terms

    if (
        not PUBLIC_REFERENCE.search(q)
        or PRIVATE.search(q)
        or ACTION.search(q)
        or ACCOUNT_DATA.search(q)
    ):
        return False
    return bool(
        frame.get("variants")
        and (
            public_scope(q)
            or product_terms(q)
            or re.search(r"benefits?|markup|rewards?|lounge|फायदे|लाभ|सुविधा|फायदा", q)
        )
    )


def reference_question(lang):
    return say(
        lang,
        "clarify",
        "Which of those products do you mean?",
        "आप किस उत्पाद की बात कर रहे हैं?",
        "Aap kis product ki baat kar rahe hain?",
    )


def prospective_charge(q):
    """An advertised fee for hypothetical use, never an account history lookup."""
    if ACCOUNT_DATA.search(q) or re.search(
        r"\b(?:last|paid|yesterday|actual|already|dispute|statement|pichhl\w*|kata|lage the|kiya tha|block|enable|disable)\b|पिछल|भुगतान किया|काटा|लगा था|दिया था|ब्लॉक",
        q,
    ):
        return False
    return bool(
        re.search(
            r"\b(?:if i|if we|would i|will i|do i pay|agar|karun|nikalun)\b|अगर|यदि|करूँ|करूं|निकालूँ",
            q,
        )
        and re.search(
            r"\b(?:fees?|charges?|percentage|percent|markup|cost|pay)\b|%|शुल्क|चार्ज|फीस|प्रतिशत|मार्कअप",
            q,
        )
    )


def public_attribute(q, active):
    """A product attribute can only resolve to public evidence, never a read."""
    from dialogue.questions import ACTION, PRIVATE, personal
    from dialogue.refusals import forbidden
    from kb.retrieve import canonical

    return bool(
        active
        and not (
            PRIVATE.search(q)
            or ACTION.search(q)
            or ACCOUNT_DATA.search(q)
            or personal(q)
        )
        and not forbidden(re.sub(r"\b(?:uska|uske)\b", "", q))
        and (
            public_scope(q)
            or re.search(
                r"\b(?:free|markup|benefits?|rewards?|waived|percentage|cheaper|discount|gift|sasta)\b|%|प्रतिशत|मुफ्त|छूट|लाभ|सस्ता",
                canonical(q),
            )
        )
    )
