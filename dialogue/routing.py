"""Local boundaries for the whole-KB writer. No customer results enter these rules."""

import re

from dialogue.answers import say
from dialogue.teams import canonical_team, team

POLICY = re.compile(
    r"\b(?:penalt(?:y|ies)|charges?|fees?|tariffs?|polic(?:y|ies)|waivers?|eligib\w*|criteria|minimum balance|cheque returns?)\b|शुल्क|जुर्माना|पेनल्टी|फीस|पात्रता"
)
ELIGIBILITY = re.compile(
    r"\b(?:eligib\w*|qualif\w*|can (?:he|she|they|my .{1,20}) (?:get|open|apply|have)|age (?:limit|criteria)|apply for|mil sak\w*|khol sak\w*)\b|पात्र|योग्य|खुलवा|मिल सक|खोल सक"
)
ACCOUNT_DATA = re.compile(
    r"\b(?:outstanding|debited|deducted|billed|was charged|did i pay|existing|statement|history|actual balance|account balance|balance in|transactions?|last four|ending)\b|बकाया|कटे|कटा|आखिरी|लेनदेन"
)
REFERENCE = re.compile(
    r"\b(?:same(?!-)|both|either|those|instead|reverse|opposite|direction|again|version|variant|plus|these|that one|other one|in that case|what about|how about|then|dono|wahi|uska|uski|phir)\b|दोनों|वही|उसमें|उसका|बदले|कर दें|की जगह"
)


def public_scope(q):
    return bool(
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


def resolve_team(question, history=(), suggestion=None):
    direct = team(question)
    if direct != "General":
        return direct
    proposed = canonical_team(suggestion)
    if proposed != "General":
        return proposed
    for caller, reply in reversed(history):
        for text in (caller, reply):
            if (target := team(text)) != "General":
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
