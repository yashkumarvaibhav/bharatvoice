"""Bounded evidence groups. Each entry retains its own immutable source ID."""

import re
from functools import cache

from kb.retrieve import body, documents, matches_vehicle, section, terms
from kb.search import months, slab_id
from kb.support import SUPPORT


def product(p):
    path = p["section"]
    # Numbered sub-products (including RD and FD) share a document heading.
    depth = 2 if len(path) > 1 and re.match(r"^\d+\.", path[1]) else 1
    return p["source"], tuple(path[:depth])


@cache
def paragraphs():
    return {p["id"]: p for p, _, _ in documents()[0] if "-p" in p["id"]}


@cache
def companions():
    rows = {p["id"]: p for p, _, _ in documents()[0]}
    groups = {}
    for anchor, extra in SUPPORT.items():
        for key in (anchor, *extra):
            # A tax note shared across debit cards does not imply a card.
            if key != anchor and key.startswith("rates-"):
                continue
            groups[key] = [rows[k] for k in (anchor, *extra) if k in rows and k != key]
    return groups


def neighbours(p):
    m = re.fullmatch(r"(.+-p)(\d+)", p["id"])
    if not m:
        return
    for delta in (-1, 1, -2, 2):
        other = paragraphs().get(m[1] + str(int(m[2]) + delta))
        if other and product(other) == product(p):
            yield other


def allowed(question, p):
    if not matches_vehicle(question, p):
        return False
    if p["id"].startswith(("rates-2-0-", "rates-3-0-")) and "fcnr" not in terms(
        section(p)
    ):
        keys = terms(question)
        residence = "nre" if "nre" in keys else "nro" if "nro" in keys else "domestic"
        return "fd" in keys and p["id"] == slab_id(months(question), residence)
    return True


def pack(question, ranked):
    """Ten anchors plus at most fourteen nearby facts, without duplicate passages."""
    seen = set()
    rows = []

    def add(p):
        key = (tuple(p["section"]), p["text"])
        if key not in seen and allowed(question, p):
            rows.append(p)
            seen.add(key)

    for p in ranked:
        add(p)
        if len(rows) == 10:
            break
    anchors = rows.copy()
    for p in anchors:
        for other in companions().get(p["id"], ()):
            add(other)
            if len(rows) >= 24:
                return rows
    for p in anchors:
        for other in neighbours(p):
            add(other)
            if len(rows) >= 24:
                return rows
    return rows


def fields(p):
    """Preserve the whole cell including exceptions. Never infer a blank or a location."""
    text = body(p)
    if not p["page"] or "|" not in text:
        return text
    cells = [c.strip() for c in text.split("|")]
    key = p["id"]
    labels = []
    if key.startswith(("rates-1-1-", "rates-1-2-")) and len(cells) >= 3:
        cells = [" | ".join(cells[:-2]), *cells[-2:]]
        labels = [
            "applicability and interest tiers",
            "urban minimum INR",
            "core minimum INR",
        ]
    elif key.startswith(("rates-2-0-", "rates-3-0-")):
        labels = p["section"][-1].split(" | ")
        if "FCNR" in section(p):
            labels = ["currency and amount", *labels]
    elif key.startswith(("rates-4-0-", "rates-3-1-")):
        labels = ["loan or tenure", "interest", "processing fee"]
    elif key.startswith("rates-4-1-"):
        labels = ["size", *[f"annual INR {k}" for k in "ABCD"]]
    elif key in {"rates-7-0-5", "rates-7-0-6", "rates-7-0-7"}:
        labels = ["service", "inward", "outgoing charge"]
    elif key in {"rates-7-0-9", "rates-7-0-10"}:
        labels = ["account", "outward", "inward"]
    elif len(cells) == 2:
        labels = ["applicability", "terms and exceptions (INR unless specified)"]
    if len(labels) != len(cells):
        return text
    return dict(zip(labels, cells, strict=True))


def evidence(p):
    return [p["id"], p["effective_date"], section(p), fields(p)]
