"""Resolve SIMULATED tariffs from known fields, never from caller text."""

from dataclasses import dataclass

from dialogue.conditions import senior_rule
from dialogue.queries import UNKNOWN, Invalid, rows
from kb.rate_table import matches


@dataclass(frozen=True)
class Selection:
    # Equivalent rows are evidence for ONE operand, even across slabs.
    applicable: tuple
    sources: tuple
    question: str = ""
    alternative: dict | None = None


def dimension(row, key):
    c = row["conditions"]
    if key == "direction":
        return c.get(key, "outward")  # The IMPS outward amounts lack an explicit tag.
    if key == "tenure":
        return (c.get("tenure_min_days"), c.get("tenure_max_days"))
    if key == "amount":
        return (c.get("amount_min"), c.get("amount_max"))
    return c.get(key)


def distinguishing(family, candidates):
    """A field matters only if conditioning on it changes the possible answers."""
    order = {
        "deposit": (
            "currency",
            "tenure",
            "customer_category",
            "callable",
            "residency",
            "amount",
        ),
        "transfer": ("direction", "channel", "amount"),
        "locker": ("size", "location_category"),
    }
    for key in order[family]:
        groups = {}
        for r in candidates:
            groups.setdefault(dimension(r, key), set()).add((r["unit"], r["value"]))
        if len({frozenset(g) for g in groups.values()}) > 1:
            return key
    raise Invalid("fact")  # conflicting prices under indistinguishable conditions


def selection(group, proof=(), question="", alternative=None):
    sources = list(proof)
    for r in group:
        sources.extend(r["source_passages"])
    if alternative:
        sources.extend(alternative["source_passages"])
    return Selection(tuple(group), tuple(dict.fromkeys(sources)), question, alternative)


def other_offer(pool, chosen, defaults, conditions):
    """One alternative with the same term and established amount basis."""
    for key in ("customer_category", "callable"):
        if key not in defaults:
            continue
        for r in pool:
            if r["value"] == chosen["value"] or r["unit"] != chosen["unit"]:
                continue
            if key == "callable" and "amount" not in conditions:
                continue  # a restricted principal cannot be assumed
            if all(
                dimension(r, k) == dimension(chosen, k)
                for k in ("residency", "tenure", "customer_category", "callable")
                if k != key
            ):
                return r
    return None


def lookup(family, fact, m, *, first=False):
    c = {
        k: v
        for k, v in m.items()
        if v not in UNKNOWN and k not in ("quantity", "attribute", "age")
    }
    product = family
    attr = {"locker": "rent", "transfer": "fee", "deposit": "rate"}[family]
    proof = []
    defaults = {}
    if family == "deposit":
        fx = c.get("residency") == "fcnr" or c.get("currency", "inr") != "inr"
        product = "fcnr" if fx else "fd"
        if fact in ("minimum", "tenure"):
            attr = "minimum deposit" if fact == "minimum" else "tenure"
            if fact == "tenure" and (
                fx or c.get("residency", "domestic") != "domestic"
            ):
                raise Invalid("fact")
            c = {}
        else:
            if fx:
                if any(
                    m.get(k, "missing") != "missing"
                    for k in ("age", "customer_category", "callable")
                ):
                    raise Invalid("currency")
                c.pop("residency", None)
            else:
                if m.get("currency") == "uncertain":
                    raise Invalid("currency")
                c.pop("currency", None)
                if type(m.get("age")) == int:
                    threshold, source = senior_rule()
                    c["customer_category"] = (
                        "senior" if m["age"] >= threshold else "regular"
                    )
                    proof.append(source["id"])
                for key, value in (
                    ("residency", "domestic"),
                    ("customer_category", "regular"),
                    ("callable", True),
                ):
                    if (
                        first
                        and key not in c
                        and m.get(key) != "uncertain"
                        and not (
                            key == "customer_category" and m.get("age") == "uncertain"
                        )
                    ):
                        defaults[key] = value
            if "tenure" in c:
                c["tenure"] = m["tenure"].key()
            minimum = next(
                r
                for r in rows(family)
                if r["product"] == product and r["attribute"] == "minimum deposit"
            )
            if "amount" in c and c["amount"] < minimum["value"]:
                return selection([], minimum["source_passages"])
    pool = [
        r for r in rows(family) if r["product"] == product and r["attribute"] == attr
    ]
    known = [r for r in pool if matches(r, c)]
    if not known:
        scope = [
            r
            for r in pool
            if all(dimension(r, k) == c[k] for k in ("residency", "currency") if k in c)
        ]
        return selection(
            [], proof + [pid for r in scope for pid in r["source_passages"]]
        )

    # Defaults are a spoken offer, never caller evidence or proof of exclusion.
    candidates = known
    for key, value in defaults.items():
        standard = [r for r in candidates if dimension(r, key) == value]
        if standard:
            candidates = standard
    if len({(r["unit"], r["value"]) for r in candidates}) > 1:
        return selection(candidates, proof, distinguishing(family, candidates))
    if (
        family != "deposit"
        and candidates[0]["value"]
        and fact == "total"
        and m.get("quantity") == "uncertain"
    ):
        return selection(candidates, proof, "quantity")
    alt = other_offer(known, candidates[0], defaults, c) if defaults else None
    return selection(candidates, proof, alternative=alt)


def first_offers(query, members):
    """Remember only the terms of a spoken offer, separately from caller evidence."""
    offers = []
    for m in members:
        try:
            result = lookup(query.family, query.fact, m, first=True)
        except Invalid:
            break
        if result.question:
            break
        group = result.applicable
        offers.append(
            {
                k: v
                for k, v in (group[0]["conditions"] if group else {}).items()
                if k in ("customer_category", "callable", "residency")
                and k not in m
                and not (k == "customer_category" and "age" in m)
                and all(r["conditions"].get(k) == v for r in group)
            }
        )
    # An unresolved comparison withholds every offer.
    return offers if len(offers) == len(members) else [{} for _ in members]
