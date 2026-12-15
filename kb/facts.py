"""Offline KB facts. Evidence is always literal, never generated prose."""

import json
import re
from functools import cache
from pathlib import Path

from dialogue.answers import DIGEST, approved, approved_passages
from kb.retrieve import UNSAFE

PATH = Path(__file__).resolve().parents[1] / "data/kb/facts.json"
VERSION = 1


def validate(row, p):
    if row["id"] != p["id"] or row["date"] != p["effective_date"]:
        return "provenance"
    quote = row["quote"]
    if not quote or quote not in p["text"] or UNSAFE.search(quote):
        return "quote"
    if not row["value"] or row["value"] not in quote:
        return "value"
    evidence = [quote, *p["section"]]
    for key in ("product", "variant", "attribute", "unit"):
        if not any(row[key] in span for span in evidence):
            return key
    if not row["attribute"] or not row["product"]:
        return "empty"
    for name, condition in row["conditions"].items():
        if not condition or not any(condition in span for span in evidence):
            return "condition_" + name
    if (
        row["unit"]
        and row["unit"] not in row["value"]
        and row["unit"] not in " ".join(p["section"])
    ):
        return "unit"
    return None


def fact(p, attribute, value, conditions, variant=""):
    # Extract units from the verified value rather than trusting an inference.
    unit = re.search(
        r"₹|%|\b(?:INR|Rs\.?|USD|EUR|CAD|GBP|months?|years?|days?|carats?|units?)\b",
        value,
        re.IGNORECASE,
    )
    return {
        "product": p["section"][0],
        "variant": variant,
        "attribute": attribute,
        "conditions": conditions,
        "value": value,
        "unit": unit[0] if unit else "",
        "date": p["effective_date"],
        "id": p["id"],
        "quote": p["text"],
    }


@cache
def table():
    data = json.loads(PATH.read_text())
    if not approved() or data["version"] != VERSION or data["kb_sha256"] != DIGEST:
        raise ValueError("Stale facts")
    rows = data["facts"]
    for row in rows:
        if validate(row, approved_passages()[row["id"]]):
            raise ValueError("Invalid compiled fact")
    return rows
