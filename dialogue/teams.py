"""One public team vocabulary for SIMULATED routing and transfer delivery."""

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
    words = terms(q)
    if words & {"fraud", "scam", "phishing", "धोखा", "ठगी", "फ्रॉड"}:
        return "Fraud"
    if words & {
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
    if words & {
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

    if "rd" in words and "loan" not in words:
        words.discard("instalment")
    if "card" in words and not words & {"upi", "neft", "imps", "rtgs"}:
        words -= {"payment", "transaction", "merchant", "भुगतान"}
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
