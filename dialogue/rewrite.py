"""Append an approved retrieval phrase. The model cannot replace caller constraints."""

import re
from typing import Literal

from kb.search import months, topic

Term = Literal[
    "",
    "fixed deposit",
    "compare savings FD",
    "FD overdraft",
    "FD premature penalty",
    "zero balance savings",
    "personal loan",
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
