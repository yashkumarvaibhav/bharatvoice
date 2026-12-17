"""Small one-axis public schedules from the SIMULATED publication."""

from dialogue import bound, queries
from dialogue.row_speech import choose, values
from kb.rate_table import key


def choices(claims, frame, focus, lang):
    """Use the complete compatible set, even if the planner named one row."""
    if not claims or not all(c.get("row_id") for c in claims):
        return []
    selected = [bound.index()[0].get(c["row_id"]) for c in claims]
    if not all(selected):
        return []
    first = selected[0]
    if (
        first["product"] in {"fd", "fcnr", "transfer", "locker"}
        or first["id"] in queries.incremental_ids()
    ):
        return []
    pool = [
        r
        for r in bound.index()[0].values()
        if all(
            r[k] == first[k]
            for k in ("product", "family", "attribute", "effective_date")
        )
        and bound.applicable(r, frame)
    ]
    if first["product"] == "cheque return":
        accounts = {
            s.split()[0]
            for s in frame.get("products", [])
            if s in ("savings", "current account")
        }
        if len(accounts) == 1:
            pool = [
                r for r in pool if key(r["variant"]).split()[0].rstrip(",") in accounts
            ]
    elif frame.get("variants"):
        pool = bound.variant_options(pool, frame["variants"])
        if len(pool) > 3 and all(r["variant"] == first["variant"] for r in selected):
            pool = [r for r in pool if r["variant"] == first["variant"]]
    if not all(r in pool for r in selected) or len(pool) < 2:
        return []
    from dialogue.grounding import Rejected

    try:
        for c in claims:
            rows, corrected, prompt = bound.select(
                c, frame, focus, lang, len(claims) > 1, []
            )
            if corrected or (not rows and not prompt):
                return []
    except Rejected:
        return []
    dims = [r["conditions"] | {"variant": r["variant"]} for r in pool]
    varying = [k for k in set().union(*dims) if len({d.get(k) for d in dims}) > 1]
    if len(varying) != 1 or varying[0] not in {
        "occurrence",
        "variant",
        "direction",
        "location_category",
        "vehicle",
        "period",
        "rate_type",
    }:
        return []
    axis = varying[0]
    if not all(d.get(axis) for d in dims) or any(
        bound.identity(r) in bound.contradictions() for r in pool
    ):
        return []
    if len({d[axis] for d in dims}) != len(pool):
        return []
    return pool


def sentence(rows, lang):
    """All labels and complete values come from the checked cells."""
    slots = [values(r, lang) for r in rows]
    attr = slots[0]["attribute"]
    if all("occurrence" in r["conditions"] for r in rows):
        year = rows[0]["attribute"] == "annual fee"
        first = choose(
            lang,
            "the first year" if year else "the first time",
            "पहले साल" if year else "पहली बार",
            "pehle saal" if year else "pehli baar",
        )
        later = choose(
            lang,
            "from the second year" if year else "thereafter",
            "दूसरे साल से" if year else "उसके बाद",
            "doosre saal se" if year else "uske baad",
        )
        product = slots[0]["product"].rsplit(" (", 1)[0]
        attr = choose(
            lang,
            f"{attr} for {product}",
            f"{product} का {attr}",
            f"{product} ka {attr}",
        )
        labels = [
            first if r["conditions"]["occurrence"] == "first" else later for r in rows
        ]
    else:
        labels = [s["product"] for s in slots]
    items = [
        choose(
            lang,
            f"{s['value']} for {label}"
            if label == s["product"]
            else f"{s['value']} {label}",
            f"{label} {s['value']}",
            f"{label} {s['value']}",
        )
        for label, s in zip(labels, slots, strict=True)
    ]
    joined = ", ".join(items[:-1]) + choose(lang, " and ", " और ", " aur ") + items[-1]
    return choose(
        lang, f"The {attr} is {joined}.", f"{attr} {joined} है।", f"{attr} {joined} hai."
    )


def charge_rows(caller, frame):
    """Recover a public tariff from its attribute, never from a personal intent."""
    import re

    from dialogue.routing import prospective_charge

    if not prospective_charge(caller):
        return []
    attrs = bound.intent_attributes(caller)
    if re.search(r"forex|foreign currency|विदेशी मुद्रा|विदेशी करेंसी", caller):
        attrs.add("markup")
    if re.search(r"\batm\b|एटीएम", caller) and re.search(
        r"withdraw|cash|nikal|निकाल", caller
    ):
        attrs.add("cash advance")
    if len(attrs) != 1:
        return []
    pool = [
        r
        for r in bound.index()[0].values()
        if r["attribute"] in attrs
        and r["product"] in ("credit card", "debit card")
        and (not frame.get("products") or r["product"] in frame["products"])
    ]
    return bound.scope(pool, frame)
