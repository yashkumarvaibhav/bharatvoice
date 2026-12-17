"""Bind deposit proposals to the caller's requested attribute before rendering."""

import re

from dialogue import bound
from dialogue.answers import Reply
from kb.retrieve import canonical, terms

PRODUCTS = {"fd", "rd", "fcnr"}
DURATION = {
    "tenure",
    "term",
    "avadhi",
    "avdhi",
    "awadhi",
    "awdhi",
    "muddat",
    "मुद्दत",
    "longest",
}
AMOUNT = {
    "amount",
    "balance",
    "instalment",
    "rakam",
    "rashi",
    "raashi",
    "paisa",
    "paise",
    "पैसे",
    "पैसा",
    "बैलेंस",
}
ATTRIBUTES = {"minimum": "minimum deposit", "tenure": "tenure"}


def unpublished(fact, lang, target):
    label = {
        "tenure": ("tenure range", "अवधि की सीमा", "tenure range"),
        "minimum": ("minimum amount", "न्यूनतम राशि", "minimum amount"),
        "age": ("age requirement", "आयु सीमा", "age limit"),
        "fee": ("fee", "शुल्क", "fee"),
        "rate": ("interest rate", "ब्याज दर", "interest rate"),
    }[fact]
    text = bound.local(
        lang,
        f"The published deposit terms do not specify the {label[0]}.",
        f"प्रकाशित जमा शर्तों में {label[1]} का उल्लेख नहीं है।",
        f"Published deposit terms mein {label[2]} nahi diya hai.",
    )
    return Reply(lang, "handoff", text, target, reason="Unpublished deposit attribute")


def requested(span):
    # Canonicalization consumes product names (including "term deposit" and
    # "सावधि जमा") before we look for separate term or deposit cues.
    words = terms(span)
    if words & {"fee", "shulk", "penalty", "जुर्माना"}:
        return ["fee"]
    if words & {"rate", "interest", "byaaj", "vyaj"}:
        # Age, amount and tenure are often inputs to a rate lookup.
        return ["rate"]
    if "age" in words and not re.search(r"\d+\s+year\s+age|age\s+\d+", span):
        return ["age"]
    facts = []
    if words & DURATION or re.search(
        r"how long|kitne (?:din|mahine|saal|samay)|कितने (?:दिन|महीने|साल|समय)", span
    ):
        facts.append("tenure")
    if words & AMOUNT or (
        (not facts or re.search(r"\b(?:and|aur)\b|और", span))
        and words & {"deposit", "jama", "जमा"}
        and (
            words & {"minimum", "nyuntam"} or re.search(r"\bkitn[ai]\b|कितन[ाी]", span)
        )
    ):
        facts.append("minimum")
    return facts


def mismatch(part, fact):
    """A rate, price or duration cannot establish an age or fee and vice versa."""
    if query := part.get("query"):
        return fact != "rate" or query.get("fact") in ATTRIBUTES
    by_id, by_passage = bound.index()
    for claim in part.get("claims", []):
        if row := by_id.get(claim.get("row_id")):
            attributes = {row["attribute"]}
        else:
            attributes = {
                r["attribute"] for r in by_passage.get(claim.get("passage_id"), [])
            }
            # Narrative passages can duplicate the comparison table.
            if re.search(
                r"minimum (?:monthly |deposit|amount)|flexible tenure",
                claim.get("quote", ""),
                re.IGNORECASE,
            ):
                return True
        if attributes.intersection(ATTRIBUTES.values()) or (
            fact != "rate" and attributes & {"rate", "uplift"}
        ):
            return True
    return False


def bind(part, span, product, fact):
    base = {"type": "public", "question": part["question"]}
    gap = base | {"_unpublished": fact}
    query = part.get("query", {})
    if fact not in ATTRIBUTES:
        if not mismatch(part, fact):
            return part
        if fact != "rate" or product == "rd":
            return gap
    # RD uses the ordinary row binder. FCNR has a minimum but no explicit
    # tenure range. Never fall through to the domestic FD default for either.
    if product == "rd" or (product == "fcnr" and fact == "tenure"):
        rows = [
            r
            for r in bound.index()[0].values()
            if r["product"] == product and r["attribute"] == ATTRIBUTES[fact]
        ]
        if len(rows) != 1:
            return gap
        return base | {"claims": [{"row_id": rows[0]["id"]}]}
    checked = {"family": "deposit", "operation": "new", **query, "fact": fact}
    if product == "fcnr" and "residency" not in checked.get("shared", {}):
        checked["shared"] = {**checked.get("shared", {}), "residency": ["fcnr", span]}
    return base | {"query": checked}


def align(parts, caller):
    """Use the caller's own words, keeping unrelated parts and conditions intact."""
    result = []
    for part in parts:
        span = part["question"].strip().casefold() if len(parts) > 1 else caller
        query = part.get("query", {})
        if (
            part.get("type") not in ("public", "not_in_kb")
            or span not in caller
            or (query and query.get("family") != "deposit")
        ):
            result.append(part)
            continue
        text = canonical(span.replace("एफसीएनआर", "fcnr"))
        text = re.sub(r"\bsaa?vadh[iy] jama\b", "fd", text)
        text = re.sub(r"\baa?vart[iy] jama\b", "rd", text)
        products = terms(text) & PRODUCTS
        if not products and query:
            products = terms(caller) & PRODUCTS
        facts = requested(text)
        if (
            len(products) != 1
            or not facts
            or (
                "minimum" in facts
                and re.search(
                    r"maturity|overdraft|borrow|maximum|loan|परिपक्व|ऋण", caller
                )
            )
        ):
            result.append(part)
            continue
        product = next(iter(products))
        result.extend(bind(part, span, product, fact) for fact in facts)
    return result
