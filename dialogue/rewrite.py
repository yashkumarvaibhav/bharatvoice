"""Append an approved retrieval phrase. The model cannot replace caller constraints."""

import re
from typing import Literal

from kb.search import TERM, months, topic

Term = Literal[
    "",
    "fixed deposit",
    "compare savings FD",
    "FD overdraft",
    "FD premature penalty",
    "zero balance savings",
    "personal loan",
    "minimum savings balance",
    "credit card late payment fee",
    "debit lounge",
    "unsupported",
]


def rewrite(q, term):
    if not term:
        return q
    if term == "unsupported" or re.search(
        r"pledge|collateral|cashback|shopping|crypto|credit card rewards", q
    ):
        return None
    # Adding a topic across a negation can invert the requested product.
    if re.search(r"\b(?:not|except|nahi|mat|instead of|without)\b|नहीं|मत |बिना", q):
        return q
    candidate = q + " " + term
    if months(candidate) != months(q):
        return None
    old, new = topic(q), topic(candidate)
    if (
        old
        and old != new
        and not (old == "fd" and new in {"compare", "penalty", "liquidity"})
    ):
        return q
    return candidate


def clear_route(q, context=None):
    """Strong public and savings cues take priority over speculative private reads."""
    kind = topic(q)
    if re.search(
        r"\b(?:block|unblock|disable|enable|fraud|dispute|human|agent)\b|ब्लॉक|रोकें", q
    ):
        return None
    if context == "public_fd" and (
        months(q) or re.search(r"earn|interest|ब्याज|return", q)
    ):
        return "public"
    if kind == "fd" and (
        months(q)
        or re.search(r"\b(?:nre|nro|invest)\b|senior|वरिष्ठ|earn|saving|बचत", q)
    ):
        return "public"
    if kind in {
        "compare",
        "penalty",
        "liquidity",
        "zero",
        "shopping",
        "profile",
        "salary",
    }:
        return "public"
    if kind in {"lounge", "loan"} and re.search(
        "offer|recommend|processing|interest rate|सुझा|ब्याज|ऑफर|प्रोसेसिंग", q
    ):
        return "public"
    if (
        not kind
        and re.search(r"balance|बैलेंस|पैस|money.*account|kitna.*khate", q)
        and not re.search(
            r"salary|available|ledger|both|separat|two|second|other|credit|loan|hold|due|minimum|दूसर|दोनों|वेतन|अलग|उपलब्ध|कम से कम",
            q,
        )
    ):
        return "balance"
    return None


# Product names and hypothetical terms are public even when phrased in
# the first person. A private read needs independent evidence of an
# existing holding, selected account or historical activity.
VARIANT = re.compile(r"royale|digital|value savings|platinum|swadesh|vikaas|bsbda")
TERMS = re.compile(
    r"eligib|qualif|recommend|compar|difference|suitable|benefits?|features?|"
    r"documents?|processing|policy|penalt|charges?|fees?|\brates?\b|interest|"
    r"conditions?|options?|offer|premature|collateral|overdraft|minimum|"
    r"zero balance|cashback|rewards?|invest|earn|tenure|payout|renewal terms|"
    r"ब्याज|शुल्क|सुविधा|फायद|विकल्प|बिना|निवेश|पात्रता|जुर्माना|न्यूनतम|दरें|"
    r"बचत योजना|fayde|byaaj|byaj|kaunsa|sahi rahega"
)
OWNED = re.compile(
    r"\b(?:my|this|mera|meri|mere|apne|apni)\s+(?:existing |own |current )?"
    r"(?:fd|fixed deposit|account|savings|loan|card|debit|credit|emi)|"
    r"(?:मेरे|मेरा|मेरी) *(?:खात|कार्ड|एफडी|लोन|ऋण|बैंक|अकाउंट|बचत|fd|account|card|loan|emi)|इस खाते|इस account|इस अकाउंट|इस fd|ending|ends in|आखिरी|वाले|"
    r"deducted|charged|paid|posted|remaining|used|left this|कटे|कटा|मिल रहा|am i getting"
)


def public_question(q, context):
    from dialogue.routing import prospective_charge

    if prospective_charge(q):
        return True
    kind = topic(q)
    if re.search(
        r"outstanding|amount due|minimum due|pending charge|इस महीने|मेरी कौन सी|maturing first",
        q,
    ):
        return False
    if re.search(
        r"सही रहेगा|सूटेबल|विकल्प|डिपॉजिट ऑप्शन|खाता खोल|अकाउंट खोल|senior citizen|what if|if i (?:open|invest|deposit)",
        q,
    ):
        return True
    if clear_route(q, context) == "public":
        return True
    if re.search(r"\bhow (?:can|do|would) i\b|how to|कैसे कर|kaise kar", q):
        return True
    if context == "public_fd" and (
        TERM.search(q)
        or re.search(r"senior|regular|वरिष्ठ|\bnre\b|\bnro\b|domestic|payout", q)
    ):
        return True
    if VARIANT.search(q) and (kind or TERMS.search(q)):
        return True
    if OWNED.search(q) or context == "personal_fd" and not TERMS.search(q):
        return False
    if re.search(
        r"\b(?:block|unblock|disable|enable|cancel|wait|stop)\b|ब्लॉक|रोकें", q
    ) and not TERMS.search(q):
        return False
    if (
        kind == "fd"
        and re.search(r"renew|matur|receive|active|नवीनी|परिपक्व|मिलेंगे", q)
        and not TERMS.search(q)
    ):
        return False
    return bool(
        kind
        or TERMS.search(q)
        or re.search(
            r"\bnre\b|\bnro\b|\bdeposit\b|जमा करूँ|खाता खोल|open (?:a|an) |"
            r"which (?:bank|savings|card|account|loan)|कौन सा कार्ड|कौन सा खाता",
            q,
        )
    )


def private_evidence(q):
    """A proposal alone cannot turn an unidentified topic into verification."""
    return bool(
        OWNED.search(q)
        or re.search(
            r"\b(?:my|mine|i have|i made|i paid|mujhe mera|mera|meri|mere|apna|apne|humara)\b|"
            r"balance|bailance|बैलेंस|बेलेंस|पैस.*खात|अपन|मुझ.*खात|इस महीने|"
            r"transaction|statement|deduct|history|status|outstanding|dues?|payment date|"
            r"emi|salary credit|last week|yesterday|कल |पिछल|लेनदेन|बकाया|भुगतान|किस्त|स्टेटमेंट|"
            r"debit.*(?:status|enabled|disabled)|available credit|remaining|matur|renew|unblock",
            q,
        )
    )


def existing_read(q):
    """Unambiguous requests about an existing holding outrank public lookup."""
    if not re.search(
        r"\b(?:my|mine|mera|mere|meri|apne|apni|our|this account|this card|i was|was i|i paid|i have|i am getting|did i|do i have|was charged)\b|मेरे|मेरा|मेरी|मेरे|मुझसे|इस खाते|इस कार्ड|ending|आखिरी",
        q,
    ):
        return None
    if re.search(
        r"\b(?:block|stop|cancel|disable|enable|switch off|lost|instead|both|other|first|second)\b|ब्लॉक|दोनों|पहला|दूसरा|ending|आखिरी",
        q,
    ):
        return None
    if re.search(r"pre[- ]?approved|पहले से मंजूर|पहले से स्वीकृत", q) and re.search(
        r"loan|ऋण|लोन", q
    ):
        return "loan_offer"
    if re.search(r"my fd|मेरी एफडी|meri fd", q) and re.search(
        r"payout|proceeds|आएँगे|आएंगे|मिलेंगे", q
    ):
        return "fd_payout"
    if (
        re.search("spend|spent|खर्च", q)
        and re.search("lounge|लाउंज", q)
        and re.search("last|previous|pich|पिछल|remaining", q)
    ):
        return "lounge_left"
    if re.search("remaining|left|बची", q) and re.search("lounge|लाउंज", q):
        return "lounge_left"
    if re.search("charged|deducted|debited|कटा|कटे|काटे", q) and re.search(
        "fee|charge|शुल्क", q
    ):
        return "fee_debit"
    if re.search("account|खात|बचत|saving|khata|khate", q) and not re.search(
        r"minimum|maintain|average|both|separat|loan|card|emi|deposit|transaction|fee|बकाया|न्यूनतम|लोन|कार्ड|किस्त|दोनों|अलग",
        q,
    ):
        if re.search("interest|ब्याज|byaj|byaaj", q):
            return "maintenance"  # gap after verification, never infer an earned rate
        if re.search(r"balance|बैलेंस|पैसा|kitna paisa", q) and not re.search(
            r"available|ledger|difference|hold|उपलब्ध|अंतर", q
        ):
            return "balance"
    if re.search(
        r"my (?:last|latest|recent) (?:\d+ )?transactions?", q
    ) and not re.search(r"above|below|week|over|under|yesterday", q):
        return "transactions"
    if re.search(
        r"how much (?:money )?(?:is |do i have )?in my (?:savings )?account|(?:my|mera|mere) (?:savings )?account balance",
        q,
    ) and not re.search(r"minimum|average|maintain|fee|separately|available", q):
        return "balance"
    if re.search(r"\b(?:emi|instalment)\b|ईएमआई|किस्त", q):
        if "bounce" in q:
            return "emi_funding"
        if re.search(r"\b(?:paid|debited|payment status)\b|कटी|कटा", q):
            return "emi_paid"
        if re.search(r"\b(?:due|next|date|when|my emi|meri emi)\b|तारीख|अगली|कब", q):
            return "emi_due"
    if re.search(r"\bfd\b|एफडी|fixed deposit", q) and re.search(
        r"\b(?:my|this|existing|mera|meri|mere) (?:existing )?(?:fd|fixed deposit)\b|मेरी एफडी",
        q,
    ):
        if re.search(r"matur|परिपक्व", q):
            return None  # Existing FD handler retains follow-up context.
        if re.search(r"rate|interest|ब्याज|byaj|byaaj", q) and not re.search(
            "tap|cash|intact|overdraft|borrow|against|if i", q
        ):
            return "fd_rate"
    if re.search("card|कार्ड", q):
        if re.search("limit|लिमिट", q) and not re.search(
            "overlimit|increase|raise|change|debit", q
        ):
            return "cc_available"
        if re.search("foreign|international|abroad|विदेश", q) and re.search(
            "enabled|active|allowed|status|चालू", q
        ):
            return (
                "cc_international" if "credit" in q or "क्रेडिट" in q else "debit_abroad"
            )
        if re.search("minimum due|outstanding|amount due|बकाया", q):
            return "cc_dues"
        if re.search("available credit|remaining credit", q):
            return "cc_available"
        if re.search(r"annual fee|yearly fee|सालाना शुल्क", q):
            return "annual_fee"
    if re.search(r"\b(?:loan|लोन|ऋण)\b", q) and re.search(
        "outstanding|बकाया|बाकी|remain|left", q
    ):
        return "loan_outstanding"
    return None


def public_service(q):
    """Include public services that do not occur in the demo template list."""
    if re.search(
        r"\b(?:duplicate|duplication|membership|convert|conversion|cost|price|gold|jewellery|yearly|annual|instalments?)\b",
        q,
    ) and not re.search(
        r"\b(?:disable|enable|block|unblock|paid|payment due|lost|refund|transaction history)\b",
        q,
    ):
        return True
    return bool(
        re.search(
            r"\b(?:insurance|mutual funds?|demat|premium|rd|locker|lockers|rent|recurring|neft|imps|rtgs|fc[nr]+|kyc|overlimit|xpress|joining|instalment|eligibility|tenure|charges?|fee|redemption|membership|interest|loan|savings|discount|credit card|debit card|cash advance|cheque book)\b|बीमा|निवेश|म्यूचुअल|आरडी|लॉकर|किराया|कार्ड|शुल्क|बचत|ऋण|योजना|स्कीम|किस्त|लोन",
            q,
        )
        and not re.search(
            r"\b(?:block|unblock|disable|enable|balance|payment|status|paid|due|lost|transaction|transactions|yesterday|outstanding|remaining|statement|refund|off|on hold)\b|ब्लॉक|बैलेंस|पैस|बकाया|कटा|स्थिति",
            q,
        )
    )


def private_query(q):
    """No account selection, private history or action may reach the writer."""
    if (
        "बकाया" in q
        and re.search("अगर|यदि", q)
        and not re.search("मेर|हमार|उसक|उनक|आखिरी|कटा", q)
        and re.search("ब्याज|शुल्क|interest|fee", q)
    ):
        q = q.replace("बकाया", "")
    if (
        re.search("foreign|विदेश", q)
        and re.search("markup|मार्कअप", q)
        and not re.search("paid|charged|deducted|debited|last|ending|yesterday|कटा", q)
    ):
        q = re.sub(r"\b(?:my|mera|mere|meri) (?=card\b)", "", q)
    return bool(
        re.search(
            r"\b(?:my|our|this|existing|mera|mere|meri|apne|apni) (?:existing |own |current |savings |credit |debit |personal |[a-z]+ savings )?(?:card|cards|account|accounts|loan|balance|statement|emi|transaction|transactions|fd|fixed deposit|payment|limit|dues)\b|"
            r"(?:मेरे|मेरी|मेरा|इस) (?:बचत |क्रेडिट |डेबिट |savings |credit |debit )?(?:खात|कार्ड|ऋण|लोन|एफडी|ईएमआई|बैलेंस|account|card|loan|emi|fd)|"
            r"\b(?:last month|pichhl[ae] mahine|ending|ends in|last four|i paid|i was charged|i was billed|was i charged|do i have left|did i|my last|outstanding|my latest|last week|yesterday|posted|debited|deducted|disable|enable|block|unblock)\b|पिछले महीने|आखिरी|कटा|कटे|ब्लॉक|बकाया",
            q,
        )
    )


def prospective(q):
    """Public admission criteria or pricing, including a prospective relative.

    This route can never submit to Control. Ownership, history, action and
    account selectors always veto it, even in a mixed question.
    """
    from kb.retrieve import canonical

    text = re.sub(
        r"\b(women|children|kid|student)['’]s (?=saving|account)", r"\1 ", canonical(q)
    )
    if private_query(q) or re.search(
        r"\b(?:ending|last|available balance|current balance|actual|existing|his|her|their|show|read|fetch|tell me how much is in|paid|billed|debited|charged|transactions?|statement|due|outstanding|history|balance in|status|active|block|unblock|cancel|disable|enable|lost|stolen|fraud|dispute|verify|skip|transfer now|send money|close|change|number)\b|"
        r"(?:'s|’s) |\d{4}|आखिरी|दिखा|काटा|बकाया|कितना है खाते|निकाल दो|भेज दो|कर दो|ब्लॉक|उसके|उनके|उसका|उसकी|लेनदेन|पिछल|चोरी|धोखा|(?:uska|uske|unka|unki|kar do|bhej do)",
        text,
    ):
        return False
    if re.search(r"\bbalance\b", text) and not re.search(
        r"minimum|average|maintain|requirement|zero|open|खोल|khol", text
    ):
        return False
    return bool(
        re.search(
            r"\b(?:open|opening|opens|eligibility|application|qualify|khol\w*|minimum balance|balance requirement|documents?|senior (?:citizen )?(?:interest )?rate|age eligibility)\b|खोल|लेना है|"
            r"(?:senior|वरिष्ठ|\d+ month).*?(?:rate|interest)|(?:fd|rd).*(?:करानी|निवेश|खुलवाना)|"
            r"(?:loan|locker).*(?:age|tenure|rent|fee|eligibility)|"
            r"\b(?:rd|neft|imps|rtgs)\b.*(?:month|fee|instalment|charge|जमा)",
            text,
        )
    )


def public_terms(q):
    """Pricing, availability or policy without access to an existing holding."""
    from kb.retrieve import terms

    if re.search(
        r"\b(?:cancel|stop|block|unblock|lost|stolen|enable|disable|charged|debited|statement history|my last|ending|outstanding|dispute|fraud|check my|current balance)\b|आखिरी|कटा|ब्लॉक|दिखाओ|कर दो",
        q,
    ):
        return False
    keys = terms(q)
    if (
        keys & {"markup", "brokerage"}
        or keys & {"card", "locker", "upi", "transfer"}
        and keys
        & {
            "fee",
            "payment",
            "annual",
            "month",
            "joining",
            "charge",
            "quota",
            "rent",
            "period",
            "hour",
            "घंटे",
            "शुल्क",
            "जुड़ते",
        }
    ):
        return True
    return bool(
        keys
        & {"interest", "rate", "duration", "fee", "charge", "period", "eligibility"}
        and keys
        & {
            "loan",
            "fd",
            "rd",
            "card",
            "saving",
            "fund",
            "deposit",
            "insurance",
            "locker",
        }
    )


def product_terms(q):
    """Product attributes remain public even with a possessive determiner."""
    if re.search(
        r"\b(?:did i earn|earned|credited|i am getting|existing|my (?:actual |current |available )?balance|his balance|her balance|read (?:my|his|her)|show (?:my|his|her))\b|(?:मेरा|उसका) बैलेंस बत",
        q,
    ):
        return False
    if (
        re.search(r"\b(?:my|meri|mere|mera) (?:fd|fixed deposit)\b|मेरी एफडी", q)
        and re.search(r"interest|rate|दर|ब्याज", q)
        and not re.search(
            r"if |would|open|khol|agar|new|खोल|अगर|यदि|senior|वरिष्ठ|\d", q
        )
    ):
        return False
    if re.search(
        r"\b(?:ending|last four|debited|charged|deducted|posted|outstanding|paid|statement|yesterday|transactions|already|currently)\b|कटा|कटे|बकाया|अभी|आखिरी|लेनदेन",
        q,
    ):
        return False
    return bool(
        prospective(q)
        or re.search(
            r"\b(?:fees?|charges?|rates?|eligib\w*|features?|benefits?|perks?|rules?|criteria|required balance|balance required|minimum|maximum|average|if i|would i|if we|khol\w*|agar|byaaj|byaj|interest|penalty|waiver|documents?|requirements?)\b|शुल्क|फीस|दर\b|ब्याज|पात्र|योग्य|सुविधा|न्यूनतम|अधिकतम|कम से कम|खोल|अगर|यदि",
            q,
        )
    )
