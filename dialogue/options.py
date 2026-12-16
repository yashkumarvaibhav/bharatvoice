"""Resolve a bounded public choice from typed, compatible publication rows."""

from dialogue import bound, queries
from dialogue.row_speech import choose, values
from dialogue.spoken import tariff_text
from kb.rate_table import key


def dimensions(row):
    return {**row["conditions"], "variant": row["variant"]}


def choices(claims, frame, axis):
    """Return one axis only. No cross-product of unconfirmed dimensions."""
    # On an explicit comparison the varying field is the question,
    # not a filter selecting just the first member mentioned.
    if axis not in ("variant", "options"):
        frame = {k: v for k, v in frame.items() if k != axis}
    table = bound.index()[0]
    selected = [table.get(c.get("row_id")) for c in claims]
    if not all(selected) or not selected:
        return []
    first = selected[0]
    if (
        first["product"] in {"fd", "fcnr", "transfer", "locker"}
        or first["id"] in queries.incremental_ids()
    ):
        return []

    def same(r):
        return all(
            r[k] == first[k]
            for k in ("product", "family", "attribute", "effective_date")
        )

    if not all(same(r) and bound.applicable(r, frame) for r in selected):
        return []
    pool = [r for r in table.values() if same(r) and bound.applicable(r, frame)]
    if len(selected) > 1:
        pool = selected
    elif frame.get("variants"):
        pool = bound.variant_options(pool, frame["variants"])
    groups = []
    for dim in (
        (
            "occurrence",
            "variant",
            "direction",
            "location_category",
            "vehicle",
            "period",
            "rate_type",
        )
        if axis == "options"
        else (axis,)
    ):

        def signature(r, dim=dim):
            return {k: v for k, v in dimensions(r).items() if k != dim}

        matches = [
            r
            for r in pool
            if signature(r) == signature(first) and dimensions(r).get(dim)
        ]
        if not all(r in matches for r in selected):
            continue
        if len(matches) > 1 and len(matches) == len(
            {dimensions(r)[dim] for r in matches}
        ):
            groups.append(matches)
    if len(groups) != 1:
        return []
    group = groups[0]
    if any(bound.identity(r) in bound.contradictions() for r in group):
        return []
    named = set(frame.get("variants", []))
    if len(named) > 1 and len({key(r["variant"]) for r in group} & named) < len(named):
        return []
    return group


def sentence(rows, lang):
    """All labels and complete values come from the checked cells."""
    slots = [values(r, lang) for r in rows]
    for row, slot in zip(rows, slots, strict=True):
        if row["product"] == "cheque return" and lang != "en":
            outward = row["conditions"]["direction"] == "outward"
            savings = row["variant"] == "Savings Accounts"
            account = choose(
                lang,
                "",
                "बचत खाते" if savings else "चालू या ओवरड्राफ्ट खाते",
                "savings account" if savings else "current ya overdraft account",
            )
            direction = choose(
                lang,
                "",
                "जावक" if outward else "आवक",
                "outward" if outward else "inward",
            )
            slot["product"] = choose(
                lang,
                "",
                f"{account} में {direction} चेक वापसी",
                f"{account} mein {direction} cheque return",
            )
        slot["value"] = tariff_text(slot["value"], lang)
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
