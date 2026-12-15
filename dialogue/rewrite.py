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
