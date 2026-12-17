"""Small one-axis public schedules from the SIMULATED publication."""

import re

from dialogue import bound, queries
from dialogue.answers import approved_passages
from dialogue.calculation import requested
from dialogue.row_speech import choose, values
from kb.rate_table import key
from kb.retrieve import canonical


def passage_options(claims, caller, lang):
    """Render the named columns of a verified comparison passage."""
    if 2 <= len(claims) <= 3:
        # A prose comparison may be split across sibling paragraphs.
        sources = [approved_passages().get(c.get("passage_id")) for c in claims]
        if not all(
            s
            and not s["page"]
            and s["id"] not in bound.index()[1]
            and c.get("quote")
            and c["quote"] in s["text"]
            for s, c in zip(sources, claims, strict=True)
        ):
            return None
        if len({(p["source"], tuple(p["section"])) for p in sources}) != 1:
            return None
        labels = [set(re.findall(r"\b[A-Z]{2,}\b", p["text"])) for p in sources]
        if any(len(x) != 1 for x in labels) or len(set.union(*labels)) != len(sources):
            return None
        if not all(next(iter(x)).lower() in canonical(caller).split() for x in labels):
            return None
        lines = [p["text"].rstrip(".।") for p in sources]
        return ", ".join(lines[:-1]) + choose(
            lang, ", while ", " और ", " aur "
        ) + lines[-1] + ".", sources
    if len(claims) != 1 or claims[0].get("row_id"):
        return None
    c = claims[0]
    source = approved_passages().get(c.get("passage_id"))
    if (
        not source
        or not c.get("quote")
        or c["quote"] not in source["text"]
        or source["id"] in bound.index()[1]
    ):
        return None
    cells = source["text"].split(" | ")
    if not cells[0].startswith("Feature = ") or not all(
        " = " in cell for cell in cells
    ):
        return None
    feature = cells[0].split(" = ", 1)[1]
    q = canonical(caller)
    columns = [cell.split(" = ", 1) for cell in cells[1:]]
    selected = [
        (k, v) for k, v in columns if re.search(r"\b" + re.escape(key(k)) + r"\b", q)
    ]
    if not 2 <= len(selected) <= 3 or not set(key(feature).split()) & set(q.split()):
        return None
    clauses = [
        choose(lang, f"{v} for {k}", f"{k} में {v}", f"{k} mein {v}") for k, v in selected
    ]
    joined = (
        ", ".join(clauses[:-1]) + choose(lang, " and ", " और ", " aur ") + clauses[-1]
    )
    return choose(
        lang,
        f"The {feature} is {joined}.",
        f"{feature} {joined} है।",
        f"{feature} {joined} hai.",
    ), [source]


def comparison_rows(caller, frame, previous):
    """Resolve named partners using the published variants, never their prices."""
    q = canonical(caller).replace("रुपे", "rupay").replace("क्लासिक", "classic")
    names = frame.get("variants", [])
    attrs = bound.intent_attributes(q)
    # Expand a shared product prefix ("network tier A vs tier B") only
    # when every published sibling is known and the fee basis is unique.
    if (not attrs or attrs == {"annual fee"}) and re.search(
        r"fee|charge|शुल्क|फीस|annual", q
    ):
        tokens = set(re.findall(r"\w+", q))
        siblings = {}
        for r in bound.index()[0].values():
            variant = key(r["variant"]).split()
            if (
                r["product"] == "debit card"
                and r["attribute"] == "annual fee"
                and len(variant) == 2
                and variant[0] in tokens
            ):
                siblings.setdefault(variant[0], []).append(r)
        for pool in siblings.values():
            named = [r for r in pool if key(r["variant"]).split()[1] in tokens]
            if (
                len(named) == 2
                and len(pool) == 2
                and all(not r["conditions"] for r in pool)
            ):
                return named
    if re.search(r"cheque|चेक", q) and re.search(r"return|bounce|वापसी|बाउंस", q):
        group = [
            r
            for r in bound.index()[0].values()
            if r["product"] == "cheque return" and bound.applicable(r, frame)
        ]
        if group:
            account = set(frame.get("products", []))
            if re.search(r"\bcurrent\b|चालू", q):
                account.add("current account")
            if "savings" in account and "current account" not in account:
                group = [r for r in group if key(r["variant"]) == "savings"]
            elif "current account" in account and "savings" not in account:
                group = [r for r in group if key(r["variant"]).startswith("current")]
            if frame.get("occurrence") and not frame.get("direction"):
                # Only inward fees distinguish the ordinal of a return.
                group = [r for r in group if r["conditions"]["direction"] == "inward"]
            if 2 <= len(group) <= 3:
                return group
    if requested(caller) not in ("difference", "lowest", "highest"):
        return []
    old = [bound.index()[0][i] for i in previous]
    if (
        not attrs
        and 2 <= len(old) <= 3
        and (not frame.get("products") or old[0]["product"] in frame["products"])
        and not set(names) - {key(r["variant"]) for r in old}
        and len({(r["product"], r["attribute"]) for r in old}) == 1
    ):
        return old
    if attrs == {"markup"} and 2 <= len(names) <= 3:
        rows = [
            r
            for r in bound.index()[0].values()
            if r["attribute"] == "markup"
            and key(r["variant"]) in names
            and r["product"] in frame.get("products", [])
        ]
        if len(rows) == len(names) == len({key(r["variant"]) for r in rows}):
            return rows
    return []


def choices(claims, frame, focus, lang):
    """Use the complete compatible set, even if the planner named one row."""
    if claims and all(c.get("passage_id") and c.get("quote") for c in claims):
        table = bound.index()[1]
        ids = {c["passage_id"] for c in claims}
        if not ids <= table.keys() or not all(
            c["quote"] in approved_passages()[c["passage_id"]]["text"] for c in claims
        ):
            return []
        claims = [
            {"row_id": r["id"]}
            for pid in sorted(ids)
            for r in table[pid]
            if bound.applicable(r, frame)
        ]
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
        if re.search(r"\bcurrent\b|चालू", focus):
            accounts.add("current")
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
    if (
        all("occurrence" in r["conditions"] for r in rows)
        and len({r["variant"] for r in rows}) == 1
    ):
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


def transfer_options(caller):
    """Keep recipient language from introducing a second, outgoing direction."""
    from dialogue.call_state import update

    q = canonical(caller)
    if requested(q) or not re.search(r"fee|charge|cost|शुल्क|चार्ज", q):
        return
    frame = update({}, caller)
    channels = frame.get("channel", [])
    if not channels or frame.get("products") != ["transfer"] or frame.get("amount"):
        return
    receiving = re.search(r"\bsends? me\b|मिलने|मिलें|milne|mujhe bhej|मुझे भेज", q)
    if receiving and not re.search(r"outward|outgoing|sending|जावक", q):
        frame["direction"] = ["inward"]
    query = {"family": "transfer", "operation": "new", "fact": "fee"}
    if frame.get("direction") == ["inward"] and len(channels) >= 2:
        return query | {
            "operation": "compare",
            "shared": {"direction": ["inward", caller]},
            "alternatives": [{"fields": {"channel": [ch, caller]}} for ch in channels],
        }
    if (
        len(channels) == 1
        and not frame.get("direction")
        and not re.search(r"bhej|भेज|पैसे|send|receiv|credit|debit", q)
    ):
        return query | {"shared": {"channel": [channels[0], caller]}}
