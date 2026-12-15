"""Bounded evidence groups. Each entry retains its own immutable source ID."""

import re
from functools import cache

from kb.retrieve import body, documents, section


def product(p):
    path = p["section"]
    # Numbered sub-products (including RD and FD) share a document heading.
    depth = 2 if len(path) > 1 and re.match(r"^\d+\.", path[1]) else 1
    return p["source"], tuple(path[:depth])


@cache
def paragraphs():
    return {p["id"]: p for p, _, _ in documents()[0] if "-p" in p["id"]}


def neighbours(p):
    m = re.fullmatch(r"(.+-p)(\d+)", p["id"])
    if not m:
        return
    for delta in (-1, 1, -2, 2):
        other = paragraphs().get(m[1] + str(int(m[2]) + delta))
        if other and product(other) == product(p):
            yield other


def pack(question, ranked):
    """Expand only within a product. Keep heading rows and compact table context."""
    rows = {}

    def add(p):
        if p["id"] not in rows and len(rows) < 22:
            rows[p["id"]] = p

    for p in ranked[:15]:
        add(p)
    for p in ranked[:8]:
        for n in neighbours(p):
            if n["section"] == p["section"]:
                add(n)
    for p in ranked[:5]:
        for n in neighbours(p):
            add(n)
    return list(rows.values())


def fields(p):
    text = body(p)
    if not p["page"] or "|" not in text:
        return text
    cells = [c.strip() for c in text.split("|")]
    labels = [s.strip() for s in p["section"][-1].split("|")]
    if labels == ["Urban", "Core"] and len(cells) >= 3:
        cells = [" | ".join(cells[:-2]), *cells[-2:]]
        labels = [
            "applicability and interest tiers",
            "urban minimum INR",
            "core minimum INR",
        ]
    elif labels == list("ABCD"):
        labels = ["size", *[f"annual INR {k}" for k in labels]]
    elif len(labels) == len(cells) - 1:
        labels = ["applicability", *labels]
    elif len(cells) == 2:
        labels = ["applicability", "terms including exceptions (INR unless specified)"]
    elif len(cells) == 3 and "Inward" in cells[1]:
        labels = ["service", "inward", "outward"]
    if len(labels) != len(cells):
        return text
    return dict(zip(labels, cells, strict=True))


def evidence(p):
    columns = fields(p)
    # Exact text is retained for span validation. The heading carries the
    # ordered column names, not a synthetic rephrasing of the passage.
    heading = section(p)
    if isinstance(columns, dict):
        names = " | ".join(columns)
        if names not in heading:
            heading += " / " + names
    return [p["id"], p["effective_date"], heading, p["text"]]
