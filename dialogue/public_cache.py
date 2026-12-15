"""Original 07c public menu. Frozen before validation and independently pinned."""

import hashlib
import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from dialogue.answers import DIGEST, Reply, approved, approved_passages
from dialogue.conditions import bind_columns, relation, scope
from dialogue.evidence import check
from dialogue.grounding import Rejected
from kb.phrasing import normalise
from kb.search import DATE

MANIFEST = Path(__file__).resolve().parents[1] / "bench/eval-07c/public-manifest.json"
PIN = "b03816fe55ca70a6fa809e7f8862c71e801f323487d0e7a75e30bdcf8d981afe"


@dataclass(frozen=True)
class Cached:
    subject: str
    attribute: str
    value: str
    qualifiers: str
    responses: dict


def verify(fact, q, rows, text):
    """Match reviewed sentences against their own immutable source spans.

    The entire source paragraph is the quote for a frozen menu item. A
    composite reply may include a companion condition from another row.
    """
    anchor = rows[0]
    quotes = [p["text"] for p in rows]
    if any(
        p != approved_passages().get(p["id"])
        or p["page"]
        and p["effective_date"] != DATE
        for p in rows
    ):
        raise Rejected("citation")
    if anchor["page"]:
        if DATE not in text:
            raise Rejected("date")
        text = text.split(DATE)[0]
    # Frozen composites are reviewed against the full set of pinned spans.
    span = " ".join(quotes)
    check(q, anchor | {"text": span}, span, text, composite=True)
    scope(q, anchor, quotes[0], fact.qualifiers, text)
    relation(text, " ".join(quotes))
    bind_columns(q, anchor, quotes[0], fact.qualifiers, text)


@cache
def entries():
    raw = MANIFEST.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN or not approved():
        raise Rejected("digest")
    data = json.loads(raw)
    if data["sha256"] != DIGEST:
        raise Rejected("digest")
    result = {}
    for item in data["facts"]:
        rows = tuple(approved_passages()[src["id"]] for src in item["sources"])
        fact = Cached(
            item["subject"],
            item["attribute"],
            item["value"],
            item["applicability"],
            item["responses"],
        )
        for text in fact.responses.values():
            verify(fact, item["forms"][0], rows, text)
        result[item["anchor"]] = fact, item["forms"], rows
    return result


def key(q):
    q = normalise(q).strip(" ?!.।")
    q = re.sub(
        r"^(?:please |can you |could you )?(?:tell me |what is |what are |how much is |how much are )?(?:the )?",
        "",
        q,
    )
    q = re.sub(
        r" (?:please|kitn[ai] hai|kya hai|batao|bataiye|कितन[ाी] है|क्या है|बताएं|बताइए)$",
        "",
        q,
    )
    return " ".join(q.split())


@cache
def lookup():
    names = {}
    for anchor, (_, forms, _) in entries().items():
        for form in forms:
            if names.setdefault(key(form), anchor) != anchor:
                raise ValueError("Ambiguous public intent")
    return names


def render(anchor, lang):
    fact, _, rows = entries()[anchor]
    if not approved():
        raise Rejected("digest")
    return Reply(lang, "answer", fact.responses[lang], citations=rows)


def match(q, lang):
    if approved() and (anchor := lookup().get(key(q))):
        return render(anchor, lang)
    return None
