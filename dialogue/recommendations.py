"""Reviewed needs and conditions pinned together to the approved publication."""

import re

from dialogue.answers import Reply, approved, approved_passages, grounded_numbers
from dialogue.cache_writer import public_only
from kb.search import DATE

FAMILIES = {
    "Cards": r"\bcards?\b",
    "Accounts": r"\baccounts?\b|\bsavings\b",
    "Deposits": r"\b(?:deposits?|fd|rd)\b",
    "Loans": r"\bloans?\b",
}
CHOICE = r"\b(?:which|recommend\w*|suggest\w*|best|suitable|suits?|choose|options?|looking for)\b"
NEEDS = {
    "kids": ("Accounts Cards", r"\b(?:kid|child|minor|son|daughter|children)s?\b"),
    "salary": ("Accounts", r"salary|payroll"),
    "digital": (
        "Accounts",
        r"(?:zero|nil|no|without|cannot|can't|low)[ -].{0,28}balance|paperless|video kyc|open online",
    ),
    "lounge": ("Cards Accounts", r"lounge"),
    "shopping": ("Cards", r"online|e-?commerce"),
    "locker": ("Accounts", r"locker"),
    "monthly": ("Deposits", r"monthly|every month|each month|regular savings"),
    "green": ("Deposits", r"environment|green|sustainab|eco[ -]?friendly"),
    "foreign": (
        "Deposits",
        r"\b(?:usd|eur|gbp|cad|euros?|dollars?)\b|foreign currency",
    ),
    "liquid": (
        "Deposits",
        r"flexib|liquid|before maturity|without breaking|early access",
    ),
    "term": ("Deposits", r"\b(?:years?|months?|days?)\b|lump sum"),
    "topup": ("Loans", r"top[ -]?up|extra|additional"),
    "renovate": (
        "Loans",
        r"renovat|home repair|repairs to an existing home|home improvement",
    ),
    "personal": (
        "Loans",
        r"personal loan|wedding|education|debt consolidation|emergency",
    ),
}

# Each entry is a complete claim bundle. Never detach a condition from its benefit.
SOURCES = {
    "kids": "casa-p401 casa-p408 casa-p409 casa-p411 casa-p430 casa-p431 casa-p432",
    "digital": "casa-p159 casa-p162 casa-p183 casa-p189 casa-p190 casa-p191 casa-p192 rates-1-1-7",
    "salary": "casa-p159 rates-1-1-7",
    "lounge": "casa-p4 casa-p36 rates-6-0-5 rates-6-0-14",
    "locker": "casa-p5 casa-p19 casa-p20",
    "monthly": "casa-p951 casa-p953 casa-p956",
    "green": "casa-p976 casa-p979 casa-p980",
    "foreign": "casa-p958 casa-p961 casa-p962 casa-p963 casa-p964 casa-p967 casa-p968",
    "liquid": "casa-p969 casa-p971 casa-p972 casa-p974 casa-p975",
    "term": "casa-p944 casa-p948 casa-p949",
    "topup": "assets-p92 assets-p93",
    "renovate": "assets-p86 assets-p87",
    "personal": "assets-p1 assets-p9",
    "terms": "rates-3-1-15 assets-p38 assets-p44 assets-p45",
    "housing": "assets-p77 assets-p78 rates-3-1-3 rates-3-1-10",
}
EN = {
    "digital": "AU Digital Savings has no minimum balance and offers video KYC in eligible locations. You need to be an Indian citizen aged 18 or older with valid KYC documents.",
    "kids": "AU Kids Savings lets parents set debit card limits for children over 10. The child must live in India, be under 18 and have the required KYC documents.",
    "salary": "Salary alone doesn't determine the right account. Do you need a salary account or would AU Digital Savings with zero minimum balance suit you, subject to eligibility?",
    "lounge": "Do you prefer debit or credit, and what's your annual fee budget? Royale debit gives 8 free domestic airport lounge visits a year after ₹5,000 spent on that card in the previous calendar quarter, with a standard annual fee of ₹1,399 that Cards should confirm for your account.",
    "shopping": "The published benefits don't distinguish cards for online shopping. Would you prefer cashback or discounts, and should I connect you to Cards?",
    "locker": "Royale Savings offers half off locker rent for one locker per family group. The group needs a ₹1 lakh average monthly balance or a ₹20 lakh FD for at least 6 months.",
    "monthly": "An AU Recurring Deposit lets you save regularly starting at ₹100 a month.",
    "green": "The AU Planet First Green FD supports sustainable sectors and requires at least ₹5,000.",
    "foreign": "For NRIs, AU FCNR (B) keeps deposits in USD, EUR, GBP or CAD with a minimum of 500 units of the chosen currency.",
    "liquid": "An overdraft against an FD of at least ₹1,000 gives instant access to money without breaking the deposit. You pay interest only on what you use.",
    "term": "An AU fixed deposit starts at ₹1,000 for 7 days to 10 years, with no rate guaranteed here. Are you a resident or an NRI, and a regular or senior customer?",
    "topup": "AU Home Top-Up provides extra funds if you have an existing home loan.",
    "renovate": "AU Home Improvement Loan is for repairs or upgrades to an existing home.",
    "personal": "An unsecured AU Personal Loan can cover education, weddings or emergencies with repayment over 12 to 60 months.",
    "profile": "Your actual terms depend on your profile, so a published maximum isn't a personal quote. Which product do you mean so I can connect you for an exact quote?",
    "terms": "AU Personal Loan interest is up to 30% a year and processing costs up to 4% of the approved amount, subject to a ₹2,000 minimum. Your exact terms depend on your profile, and Loans can confirm the quote and required documents.",
    "housing": "For a house or flat, AU Home Purchase Loan has a fixed rate ceiling of 22% for loans from ₹2 lakh to ₹500 lakh.",
    "quote": "Your terms depend on your profile — shall I connect you to Loans for an exact quote?",
    "missing": "I can't confirm a match for that need in the published terms. Would you like me to connect you to {team}?",
}
TEXT = {"en": EN}
ASK = {
    "profile",
    "personal",
    "housing",
    "term",
    "salary",
    "lounge",
    "shopping",
    "missing",
}


def select(q):
    # A prospective quote is different from an existing loan or a tariff lookup.
    if re.search(r"rate|limit|eligibility", q) and re.search(
        r"profile|fixed for everyone|same for everyone", q
    ):
        return "profile", "General"
    if (
        re.search(r"need|want|apply|looking for|recommend", q)
        and "personal loan" in q
        and re.search(r"interest|rate|fee|document", q)
    ):
        return "terms", "Loans"
    if (
        re.search(CHOICE, q)
        and re.search("buy|purchase", q)
        and re.search("home|house|flat", q)
        and "loan" in q
    ):
        return "housing", "Loans"

    if not re.search(CHOICE, q) or re.search(
        r"\b(?:rates?|included|variant|fd options|which of my)\b", q
    ):
        return None
    teams = [t for t, pattern in FAMILIES.items() if re.search(pattern, q)]
    if not teams:
        return None
    team = teams[0]
    if re.search(
        r"credit card|international lounge|without (?:any )?spend|guaranteed|crypto", q
    ):
        return "missing", team
    for key, (allowed, pattern) in NEEDS.items():
        if team in allowed.split() and re.search(pattern, q):
            if key == "topup" and "home" not in q:
                continue
            return key, team
    # Ordinary lookups (e.g. which fees apply) stay with the public writer.
    if re.search(
        r"recommend|suggest|suit|best|looking for|which (?:\w+ ){0,2}(?:card|account|loan|deposit|fd) (?:gives|offers|for|can|should|would)",
        q,
    ):
        return "missing", team
    return None


def recommend(q, lang):
    if lang not in TEXT or len(q) > 600:
        return None
    caller = public_only(q, planning=True)
    if not caller or re.search(
        r"\b(?:block|unblock|disable|enable|outstanding|statement|transactions?|ending|my balance|my card|my account)\b",
        caller,
    ):
        return None
    match = select(caller)
    if not match:
        return None
    key, team = match
    text = TEXT[lang][key].format(team=team)
    if key in {"personal", "housing"}:
        text += " " + TEXT[lang]["quote"]
    ids = SOURCES.get(key, "").split()
    if ids:
        if not approved():
            return Reply(lang, "clarify", TEXT[lang]["missing"].format(team=team))
        sources = tuple(approved_passages().get(k) for k in ids)
        if not all(
            p
            and p["source"]
            and p["section"]
            and (not p["page"] or p["effective_date"] == DATE)
            for p in sources
        ) or not grounded_numbers(text, sources):
            return Reply(lang, "clarify", TEXT[lang]["missing"].format(team=team))
    else:
        sources = ()
    return Reply(
        lang,
        "clarify" if key in ASK else "answer",
        text,
        queue="Loans" if key == "terms" else None,
        citations=sources,
    )
