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
