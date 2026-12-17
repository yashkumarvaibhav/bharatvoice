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
    if re.search(r"cheque|चेक", q) and re.search(r"return|bounce|वापसी|बाउंस|रिटर्न", q):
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
    if "revolving interest" in attrs and 1 <= len(names) <= 2:
        pool = [
            r
            for r in bound.index()[0].values()
            if r["attribute"] == "revolving interest"
            and r["product"] in frame.get("products", [])
        ]
        rows = bound.variant_options(pool, names)
        if len(names) == 1 and re.search(
            r"\bother (?:retail |au )*cards?\b|बाकी कार्ड|baaki cards?", q
        ):
            rows.extend(r for r in pool if key(r["variant"]).startswith("all other"))
        if len(rows) == 2 and len({r["id"] for r in rows}) == 2:
            return rows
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
    # Case aliases of one tariff are not separate options. Bind the cited row.
    if axis == "variant" and len({bound.identity(r) for r in pool}) == 1:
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
    if not channels or frame.get("products") != ["transfer"]:
        return
    receiving = re.search(r"\bsends? me\b|मिलने|मिलें|milne|mujhe bhej|मुझे भेज", q)
    if receiving and not re.search(r"outward|outgoing|sending|जावक", q):
        frame["direction"] = ["inward"]
    query = {"family": "transfer", "operation": "new", "fact": "fee"}
    if len(frame.get("direction", [])) == 1 and len(frame.get("amount", [])) <= 1:
        shared = {"direction": [frame["direction"][0], caller]}
        if amounts := frame.get("amount"):
            shared["amount"] = [amounts[0], caller]
        if len(channels) == 1:
            return query | {"shared": shared | {"channel": [channels[0], caller]}}
        return query | {
            "operation": "compare",
            "shared": shared,
            "alternatives": [{"fields": {"channel": [ch, caller]}} for ch in channels],
        }
    if (
        len(channels) == 1
        and not frame.get("direction")
        and not re.search(r"bhej|भेज|पैसे|send|receiv|credit|debit", q)
    ):
        shared = {"channel": [channels[0], caller]}
        if amounts := frame.get("amount"):
            if len(amounts) != 1 or not re.search(r"₹|rupees?|रुप|inr|rs\b", caller):
                return
            shared["amount"] = [amounts[0], caller]
        return query | {"shared": shared}


def fragment(q, name):
    """Only a product name and discourse words, never a new attribute."""
    rest = re.sub(r"\b" + re.escape(name) + r"\b", " ", q)
    return rest != q and not re.sub(
        r"\b(?:and|what|how|about|for|now|the|card|please|ab|aur|ka|ki|ke|liye|batao|bataiye|par|mein|bhi)\b|और|अब|के|लिए|पर|का|की|में|बताओ|बताइए|भी|कार्ड|[\s,.?।!]",
        "",
        rest,
    )


def channel_followup(caller, book):
    from dialogue.call_state import update

    latest = list(reversed(book.entries.values()))[:2]
    if not latest or latest[0].query.family != "transfer":
        return
    q = canonical(caller)
    changes = update({}, caller)
    channels = changes.get("channel", [])
    if (
        not channels
        and len(changes.get("direction", [])) == 1
        and not set(changes) - {"amount", "direction"}
        and not requested(q)
        and len(changes.get("amount", [])) <= 1
        and not re.search(r"times|baar|बार|each|हर|sends? me|mujhe bhej|मुझे भेज", q)
    ):
        entry = latest[0]
        shared = {k: [v[0], caller] for k, v in changes.items()}
        if (
            len(entry.members) == 1
            and "amount" in shared
            and entry.effective(0).get("channel")
        ):
            return {
                "family": "transfer",
                "operation": "revise",
                "ref": entry.ref(0),
                "fact": "fee",
                "shared": shared,
            }
        if (
            len(entry.members) > 1
            and all(entry.effective(i).get("amount") for i in range(len(entry.members)))
            and re.search(r"compare|both|dono|दोनों|तुलना", q)
        ):
            return {
                "family": "transfer",
                "operation": "compare",
                "fact": "fee",
                "shared": shared,
                "alternatives": [
                    {"ref": entry.ref(i)} for i in range(len(entry.members))
                ],
            }
    if (
        len(changes.get("amount", [])) == 1
        and not channels
        and len(latest[0].members) == 1
        and latest[0].effective(0).get("direction")
        and not set(changes) - {"amount"}
        and re.fullmatch(
            r"(?:and |aur |और |now |अब |ab )?(?:for |at )?[₹\d, .]+(?:(?:thousand|hundred|lakh|rupees|रुपये|हज़?ार|लाख|hazaar|ke liye|के लिए|पर|par) *)*[?।]?",
            queries.rate_slots.digits(queries.number_words(caller)).strip(),
        )
    ):
        return {
            "family": "transfer",
            "operation": "revise",
            "ref": latest[0].ref(0),
            "fact": "fee",
            "shared": {"amount": [changes["amount"][0], caller]},
        }
    if len(channels) == 1 and fragment(q, channels[0]) and len(latest[0].members) == 1:
        return {
            "family": "transfer",
            "operation": "revise",
            "ref": latest[0].ref(0),
            "fact": "fee",
            "shared": {"channel": [channels[0], caller]},
        }
    if (
        requested(q) == "lowest"
        and not channels
        and re.search(r"\b(?:two|both|dono)\b|दोनों", q)
        and len(latest) == 2
        and all(e.query.family == "transfer" and len(e.members) == 1 for e in latest)
    ):
        a, b = [e.effective(0) for e in latest]
        if (
            a.get("channel") != b.get("channel")
            and a.get("direction") == b.get("direction")
            and a.get("amount") == b.get("amount")
        ):
            return {
                "family": "transfer",
                "operation": "compare",
                "fact": "cheapest",
                "alternatives": [{"ref": e.ref(0)} for e in reversed(latest)],
            }


def subject_rows(caller, frame, previous):
    """Carry checked attributes through a bare variant change or a pair comparison."""
    if not previous:
        return []
    q = canonical(caller)
    old = [bound.index()[0][rid] for rid in previous]
    product = old[0]["product"]
    if (
        product not in ("credit card", "debit card", "savings")
        or any(r["product"] != product for r in old)
        or product not in frame.get("products", [])
    ):
        return []
    names = frame.get("variants", [])
    attrs = list(dict.fromkeys(r["attribute"] for r in old))
    if re.search(r"only once|one[ -]time|एक ही बार|सिर्फ एक बार|ek (?:hi )?baar", q):
        once = [
            r
            for r in old
            if re.search(r"one[ -]time", r["display_text"], re.IGNORECASE)
        ]
        if len(once) == 1:
            return once
    explicit = bound.intent_attributes(q)
    if (
        requested(q) in ("lowest", "highest", "difference")
        and (len(explicit) == 1 or not explicit and len(attrs) == 1)
        and len(frame.get("partners", [])) == 2
        and not any(name in q.split() for name in names)
    ):
        names = frame["partners"]
        if explicit:
            attrs = list(explicit)
    elif len(names) != 1 or not fragment(q, names[0]):
        return []
    result = []
    for attr in attrs:
        pool = [
            r
            for r in bound.index()[0].values()
            if r["product"] == product
            and r["attribute"] == attr
            and r["effective_date"]
            and bound.applicable(r, frame)
        ]
        for name in names:
            matches = bound.variant_options(pool, [name])
            if not matches or any(
                name != key(r["variant"])
                and name not in key(r["variant"]).split()
                and not key(r["variant"]).startswith(("other", "all other"))
                for r in matches
            ):
                return []
            if len(matches) > 1 and not (
                len(names) == len(attrs) == 1
                and len(matches) == 2
                and {r["conditions"].get("location_category") for r in matches}
                == {"urban", "core"}
            ):
                return []
            result.extend(matches)
    return (
        result
        if len(result) <= 3 and len({r["id"] for r in result}) == len(result)
        else []
    )


def linked_fees(claims, frame, caller):
    """A standard fee and its waivers must share one published cell."""
    if len(claims) != 1 or requested(caller) or len(frame.get("variants", [])) > 1:
        return []
    table = bound.index()[0]
    if len(claims) == 1 and (pid := claims[0].get("passage_id")) in bound.index()[1]:
        quote = claims[0].get("quote")
        if not quote or quote not in approved_passages()[pid]["text"]:
            return []
        selected = bound.index()[1][pid]
    else:
        selected = [table.get(c.get("row_id")) for c in claims]
    if not selected or not all(selected):
        return []
    first = selected[0]
    if first["product"] not in ("credit card", "debit card") or first[
        "product"
    ] not in frame.get("products", []):
        return []
    group = [
        r
        for r in bound.index()[1][first["source_passages"][0]]
        if r["attribute"] == first["attribute"]
        and r["conditions"] == first["conditions"]
        and bound.applicable(r, frame)
    ]
    if not 2 <= len(group) <= 3 or not all(r in group for r in selected):
        return []
    if not any(r["value"] == 0 for r in group) or not any(
        bound.exception_pair(r, t) for r in group for t in group
    ):
        return []
    if frame.get("variants") and not any(
        key(r["variant"]) in frame["variants"] for r in group
    ):
        return []
    return group


def starting_amount(caller, history, lang):
    """Compare only named rupee minima. Keep monthly and scheme qualifications."""
    from dialogue.call_state import update

    if (
        not history
        or not history[-1][1]
        or not re.search(
            r"these|those|which|both|इनमें|इन |दोनों|तीनों|dono|teeno|inme", caller
        )
        or not re.search(r"start|open|begin|शुरू|खोल|shuru|khol", caller)
    ):
        return
    if not re.search(r"₹|\brs\b|inr|rupees|रुपये|rupaye", caller) or update(
        {}, caller
    ).get("products"):
        return
    amounts = re.findall(
        r"(?:₹|rs\.?|inr)\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:lakh|thousand|crore|हजार|लाख))?|\d[\d,]*\s*(?:rupees|रुपये|rupaye)",
        caller,
    )
    if len(amounts) != 1:
        return
    amount = queries.read_number("amount", amounts[0])
    if not amount:
        return
    prior = canonical(history[-1][0]).replace("mutual funds", "mutual fund")
    names = update({}, prior).get("products", [])
    if (
        not 2 <= len(names) <= 3
        or set(names) - {"fd", "rd", "mutual fund"}
        or re.search(r"planet|shield|overdraft|nre|nro|tax sav", prior)
    ):
        return
    if re.search(r"three|teeno|तीनों", caller) and len(names) != 3:
        return
    rows = [
        r
        for r in bound.index()[0].values()
        if r["attribute"] == "minimum deposit"
        and r["unit"] == "INR"
        and r["product"] in names
    ]
    if len(rows) != len(set(names) - {"mutual fund"}):
        return
    from dialogue.row_speech import sentence as row_sentence

    lines = [row_sentence(r, lang) for r in rows]
    eligible = [values(r, lang)["product"] for r in rows if r["value"] <= amount]
    sources = {
        pid: approved_passages()[pid] for r in rows for pid in r["source_passages"]
    }
    if "mutual fund" in names:
        options = [
            (p, m)
            for p in approved_passages().values()
            if p["section"][0] == "AU Mutual Funds"
            and (m := re.search(r"start from as low as Rs ([\d,]+)", p["text"]))
        ]
        if len(options) != 1:
            return
        p, m = options[0]
        sources[p["id"]] = p
        lines.append(p["text"])
        if int(m[1].replace(",", "")) <= amount:
            eligible.append(
                choose(
                    lang,
                    "certain mutual fund schemes",
                    "कुछ म्यूचुअल फंड योजनाएँ",
                    "kuch mutual fund schemes",
                )
            )
    winners = ", ".join(eligible) or choose(lang, "none", "कोई नहीं", "koi nahi")
    lines.append(
        choose(
            lang,
            f"At ₹{amount}, the minimum is met for {winners}.",
            f"₹{amount} में न्यूनतम राशि पूरी होती है — {winners}।",
            f"₹{amount} mein minimum poora hota hai — {winners}.",
        )
    )
    return " ".join(lines), tuple(sources.values()), [r["id"] for r in rows]
