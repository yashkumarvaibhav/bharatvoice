"""Keyword candidates only. A caller still needs product, terms and eligibility checks."""

import json
import re
from functools import cache
from pathlib import Path


def tokens(text):
    return {
        w.rstrip("s")
        for w in re.findall("[a-z0-9]+", text.lower())
        if len(w) > 2 or w == "fd"
    }


@cache
def index():
    path = Path(__file__).resolve().parents[1] / "data/kb/passages.jsonl"
    for_index = []
    for line in path.read_text().splitlines():
        p = json.loads(line)
        for_index.append((p, tokens(p["text"]), tokens(" ".join(p["section"]))))
    return for_index


def search(query, limit=5):
    words = tokens(query) - {
        "what",
        "how",
        "the",
        "for",
        "can",
        "get",
        "are",
        "tell",
        "and",
        "account",
    }
    fd = "fd" in words or {"fixed", "deposit"} <= words
    if fd:
        words.update(["fixed", "deposit", "fd"])
    tenure = re.search(
        r"\b(\d+|one|two|three|four|five)[ -]*(years?|months?|days?)\b", query.lower()
    )

    def score(row):
        p, body, title = row
        hits = words & (body | title)
        if not hits:
            return 0
        points = 3 * len(hits) + len(words & body)
        if (
            p["page"]
            and "processing" in words
            and "processing" in title
            and "%" in p["text"]
        ):
            points += 8
        if p["page"] and words & {"rate", "fee", "charge", "balance", "interest"}:
            points += 3
            if (
                p["page"] == 1
                and "minimum" in words
                and "saving" in body
                and "|" in p["text"]
            ):
                points += 5
            if fd and "fd" in title and "%" in p["text"]:
                points += 8
                if tenure:
                    amount, unit = tenure.groups()
                    n = (
                        int(amount)
                        if amount.isdigit()
                        else ["one", "two", "three", "four", "five"].index(amount) + 1
                    )
                    months = n * (12 if unit.startswith("y") else 1)
                    # Rank by the PDF's stated inclusive endpoints. Never compute a quote here.
                    if not unit.startswith("d") and 1 <= months <= 120:
                        slab = next(
                            i
                            for i, end in enumerate(
                                (1, 3, 6, 12, 15, 18, 24, 30, 36, 45, 59, 120)
                            )
                            if months <= end
                        )
                        base = (
                            "rates-3-0-3"
                            if "nre" in words
                            else "rates-2-0-23"
                            if "nro" in words
                            else "rates-2-0-6"
                        )
                        prefix, start = base.rsplit("-", 1)
                        if p["id"] == f"{prefix}-{int(start) + slab}":
                            points += 30
        return points

    ranked = sorted(
        ((score(row), row[0]) for row in index()), key=lambda pair: -pair[0]
    )
    return [p for s, p in ranked[:limit] if s]
