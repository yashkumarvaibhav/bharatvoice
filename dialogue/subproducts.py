"""Named deposit products from the approved comparison and section headings."""

import re
from functools import cache

from dialogue.answers import approved_passages
from kb.retrieve import canonical


@cache
def catalogue():
    passages = approved_passages().values()
    result = {}
    for p in passages:
        cells = p["text"].split(" | ")
        if not cells[0].startswith("Product = ") or "Minimum Amount =" not in p["text"]:
            continue
        name = canonical(cells[0].split(" = ")[1])
        brand = re.sub(r" (?:fd|deposit)$", "", name)
        if len(brand.split()) < 2 or "against" in brand:
            continue
        aliases = {brand, name}
        for source in passages:
            if source["section"][:1] != p["section"][:1]:
                continue
            for heading in source["section"]:
                title = canonical(heading)
                if brand in title:
                    aliases.update(re.split(r" [–—-] ", title)[1:])
        result[name] = (aliases, p)
    return result


def named(q):
    q = canonical(q)
    hits = [
        name
        for name, (aliases, _) in catalogue().items()
        if any(re.search(r"\b" + re.escape(alias) + r"\b", q) for alias in aliases)
    ]
    return hits[0] if len(hits) == 1 else None


def selected(frame):
    names = frame.get("variants", [])
    if len(names) == 1 and names[0] in catalogue():
        return catalogue()[names[0]][1]


def minimum(caller, history):
    q = canonical(caller)
    if name := named(q):
        aliases, _ = catalogue()[name]
        for alias in sorted(aliases, key=len, reverse=True):
            q = q.replace(alias, "")
    if not re.sub(
        r"\b(?:and|what|how|about|for|the|au|fd|aur|ka|ki|mein|toh|wala|wali)\b|और|का|की|में|वाली|वाला|के लिए|[?.।, ]",
        "",
        q,
    ):
        q = canonical(history[-1][0]) if history else ""
    return bool(
        re.search(r"\b(?:minimum|smallest|least)\b", q)
        and not re.search(
            r"tenure|period|duration|rate|age|day|month|year|अवधि|ब्याज", q
        )
    )
