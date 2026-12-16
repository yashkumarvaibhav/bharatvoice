"""One public team vocabulary for SIMULATED routing and transfer delivery."""

import re

from kb.retrieve import terms

ACCOUNTS = "Accounts & Deposits"
INVESTMENTS = "Investments & Insurance"
TEAMS = (
    ACCOUNTS,
    "Cards",
    "Disputes",
    "Fraud",
    "Loans",
    "Payments",
    INVESTMENTS,
    "General",
)
ALIASES = {
    "Deposits": ACCOUNTS,
    "Accounts": ACCOUNTS,
    "Customer Support": "General",
    "Card Disputes": "Disputes",
    "Payment Disputes": "Disputes",
}


def canonical_team(queue):
    return queue if queue in TEAMS else ALIASES.get(queue, "General")


def team(q):
    q = q.casefold()
    words = terms(q) | set(q.split())
    if words & {"fraud", "scam", "phishing", "धोखा", "ठगी", "फ्रॉड"}:
        return "Fraud"
    if re.search(
        r"challeng(?:e|ing|ed) .{0,38}(?:charge|payment|purchase|transaction)|contest(?:ing)? .{0,38}(?:charge|debit|payment|purchase)|did not make|didn.t make|don.t recogni|नहीं किया|nahi kiya|अनधिकृत|अज्ञात",
        q,
    ) or words & {
        "dispute",
        "disputed",
        "unrecognized",
        "unrecognised",
        "unauthorised",
        "unauthorized",
        "chargeback",
        "विवाद",
    }:
        return "Disputes"
    if re.search(r"\b(?:reward[s]?|loyalty) points?\b|रिवॉर्ड|रिवार्ड", q):
        return "Cards"
    if re.search(
        r"standing instructions?|स्थायी निर्देश|यूपीआई|आईएमपीएस|एनईएफटी|आरटीजीएस", q
    ) or words & {
        "upi",
        "imps",
        "neft",
        "rtgs",
        "cheque",
        "checkbook",
        "चेक",
        "payments",
        "पेमेंट",
        "पेमेंट्स",
    }:
        return "Payments"
    if words & {"mf", "एमएफ", "बीमा", "insurance", "mutual", "निवेश"}:
        return INVESTMENTS
    if words & {"loans", "emi", "loan", "ऋण", "लोन"}:
        return "Loans"

    if re.search(r"no[- ]dues|ईएमआई", q):
        return "Loans"
    if words & {"card", "cards", "कार्ड", "कार्ड्स", "controls", "switches"}:
        return "Cards"
    if (
        words
        & {
            "kyc",
            "केवाईसी",
            "accounts",
            "deposits",
            "lockers",
            "एफडी",
            "आरडी",
            "खाते",
            "बचत",
            "जमा",
            "खाता",
        }
        or "current account" in q
    ):
        return ACCOUNTS
    # A debit entry is not itself a debit card. Explicit card, payment
    # rail and dispute cues above still take precedence.
    if words & {
        "khata",
        "khate",
        "khaata",
        "khaate",
        "अकाउंट",
        "fd",
        "rd",
        "locker",
        "deposit",
        "nre",
        "nro",
        "fcnr",
        "saving",
        "account",
    } and not words & {"card", "demat", "integratedaccount", "trading", "sip"}:
        return ACCOUNTS
    if (
        "policy" in words
        and words & {"card", "loan", "fd", "rd", "saving", "account", "locker"}
        and not words & {"health", "insurance"}
    ):
        words.discard("policy")
    for group, words_for_group in (
        (
            INVESTMENTS,
            {
                "investment",
                "insurance",
                "health",
                "policy",
                "fund",
                "mutual",
                "sip",
                "brokerage",
                "integratedaccount",
                "trading",
                "demat",
                "ambulance",
                "बीमा",
                "निवेश",
            },
        ),
        (
            "Payments",
            {
                "upi",
                "neft",
                "rtgs",
                "imps",
                "payment",
                "beneficiary",
                "merchant",
                "भुगतान",
                "transaction",
                "transfer",
                "remittance",
            },
        ),
        (
            "Cards",
            {
                "card",
                "vetta",
                "altura",
                "zenith",
                "overlimit",
                "lounge",
                "atm",
                "pos",
                "ecom",
                "swipe",
                "cashback",
                "reward",
                "point",
                "debit",
            },
        ),
        (
            "Loans",
            {
                "loan",
                "emi",
                "instalment",
                "mortgage",
                "tractor",
                "collateral",
                "foreclosure",
                "repayment",
                "किस्त",
            },
        ),
        (
            ACCOUNTS,
            {
                "deposit",
                "saving",
                "account",
                "balance",
                "fd",
                "rd",
                "nre",
                "nro",
                "fcnr",
                "locker",
                "passbook",
                "nominee",
                "पासबुक",
                "लॉकर",
                "चाबी",
                "खाता",
            },
        ),
    ):
        if words & words_for_group:
            return group
    return "General"


def destination(question, anchors=(), suggestion=None):
    """Product cues win over a proposed queue. Only supported families break ties."""
    from kb.chunks import catalogue

    direct = team(question)
    if direct != "General":
        return direct
    families = set()
    for key in anchors:
        if key not in catalogue():
            continue
        doc, path = catalogue()[key]
        family = team(path[0].casefold())
        if family == "General":
            family = {
                "Assets_KB.docx": "Loans",
                "CASA+TD KB.docx": ACCOUNTS,
                "MF HI LI 3IN1 KB.docx": INVESTMENTS,
            }.get(doc, "General")
        families.add(family)
    if len(families) == 1:
        return families.pop()
    return suggestion if suggestion in families else "General"


# A proposal may identify a subject. Only local policy selects a destination.
TOPICS = {
    "account": ACCOUNTS,
    "deposit": ACCOUNTS,
    "locker": ACCOUNTS,
    "loan": "Loans",
    "credit_card": "Cards",
    "debit_card": "Cards",
    "transfer": "Payments",
    "payment": "Payments",
    "investment": INVESTMENTS,
    "insurance": INVESTMENTS,
    "dispute": "Disputes",
    "fraud": "Fraud",
    "unknown": "General",
}
