"""Request-local operands. Construct only from privacy-cleared public text."""

import re

from dialogue.number_roles import FEE
from dialogue.numerals import integer, relative, scan

ROLES = {
    "principal",
    "transaction",
    "proposed_fee",
    "base",
    "increment",
    "replacement",
    "comparison",
}


def directory(text):
    items = []
    for n in scan(text):
        if (
            n.kind == "amount"
            or n.kind == "scalar"
            and (
                n.value >= 100
                or re.search(r"\b(?:kam|less|more)\b|कम", text[n.end :], re.IGNORECASE)
            )
        ):
            items.append(n)
    return {f"AMOUNT_{i}": v for i, v in enumerate(items, 1)}


def is_fee(text, v):
    left = text[: v.start].lower().rstrip()
    right = text[v.end :].lower().lstrip()
    return bool(
        re.search(rf"{FEE}(?: is| was| of| hai| था| है)?$", left)
        or re.match(rf"(?:ka |की |का )?{FEE}(?![a-z])", right)
    )


def prompt(text):
    entries = directory(text)
    if not entries:
        return ""
    return (
        "\nPublic amounts in order: "
        + ", ".join(f"{ref}={v.value} ({v.span(text)})" for ref, v in entries.items())
        + """
For money, set query.amount_roles to a map from every AMOUNT_n to principal, transaction, proposed_fee, base, increment, replacement or comparison. Use the reference string directly as the amount field instead of a pair. Never use a proposed_fee as a principal. For changes use {"base":"AMOUNT_1","increment":"AMOUNT_2"} or {"add":"AMOUNT_1"} relative to history. For two transfers use alternatives [{"fields":{"amount":"AMOUNT_1"}},{"fields":{"amount":"AMOUNT_2"}}] even for equal values. One occurrence repeated N times needs one amount and quantity [{"identical":N},"exact count and unit"]."""
    )


def resolve_amounts(q, text):
    """Lower references to verified pairs before the ordinary query checks.

    Historical literal pairs still have to cover the ordered directory exactly.
    No model-supplied arithmetic is trusted.
    """
    if q.family == "locker":
        return
    items = directory(text)
    roles = q.amount_roles
    if roles and (
        roles.keys() != items.keys() or any(r not in ROLES for r in roles.values())
    ):
        raise ValueError("roles")
    fees = {k for k, v in items.items() if is_fee(text, v)}
    if roles and fees != {k for k, r in roles.items() if r == "proposed_fee"}:
        raise ValueError("fee")
    operands = [k for k in items if k not in fees]
    slots = [
        m
        for m in [q.shared, *(x.fields for x in q.alternatives)]
        if "amount" in m and m["amount"] not in ("missing", "uncertain")
    ]
    used = []
    for fields in slots:
        value = fields["amount"]
        if (
            isinstance(value, list)
            and len(value) == 2
            and type(value[0]) == int
            and isinstance(value[1], str)
            and value[1] in items
            and roles
        ):
            # The reference, not a second model-supplied number, binds the value.
            value = value[1]
        # Accept a redundant literal alongside a reference only when
        # the complete corresponding original span is actually present.
        if (
            isinstance(value, list)
            and len(value) == 2
            and isinstance(value[0], str)
            and value[0] in items
        ):
            if (
                not isinstance(value[1], str)
                or value[1].casefold() not in text.casefold()
                or items[value[0]].span(text).casefold() not in value[1].casefold()
            ):
                raise ValueError("span")
            value = value[0]
        if isinstance(value, str):
            if value not in operands or roles.get(value) not in (
                "transaction",
                "principal",
                "replacement",
                "comparison",
            ):
                raise ValueError("reference")
            v = items[value]
            fields["amount"] = [integer(v.value), v.span(text)]
            used.append(value)
        elif isinstance(value, dict) and set(value) in ({"add"}, {"base", "increment"}):
            delta = value.get("add", value.get("increment"))
            if (
                not isinstance(delta, str)
                or roles.get(delta) != "increment"
                or not relative(text)
            ):
                raise ValueError("increment")
            n = integer(items[delta].value) * relative(text)
            if "base" in value:
                base = value["base"]
                if not isinstance(base, str) or roles.get(base) != "base":
                    raise ValueError("base")
                used.append(base)
                fields["amount"] = [
                    {"base": integer(items[base].value), "increment": n},
                    text,
                ]
            else:
                fields["amount"] = [{"add": n}, items[delta].span(text)]
            used.append(delta)
        else:
            if isinstance(value, dict) and "evidence" in value:
                value = [value.get("value"), value["evidence"]]
            if (
                not isinstance(value, list)
                or len(value) != 2
                or not isinstance(value[1], str)
            ):
                raise ValueError("amount")
            if roles and (
                len(used) >= len(operands)
                or roles[operands[len(used)]]
                not in (
                    "principal",
                    "transaction",
                    "comparison",
                    "replacement",
                    "increment",
                    "base",
                )
            ):
                raise ValueError("reference")
            # Map older ordered pairs by their spans, never by numeric equality.
            if (
                len(operands) == 2
                and len(slots) == 1
                and relative(text)
                and re.search(r"\b(?:by|se|plus|minus)\b|से|\+", value[1], re.IGNORECASE)
            ):
                if not all(
                    items[k].span(text).lower() in value[1].lower() for k in operands
                ):
                    raise ValueError("partial")
                used.extend(operands)
            elif len(used) < len(operands):
                ref = operands[len(used)]
                if items[ref].span(text).lower() not in value[1].lower():
                    raise ValueError("partial")
                used.append(ref)
            elif items:
                raise ValueError("extra")
    if used != operands:
        raise ValueError("incomplete")
    if len(operands) > 1 and len(slots) > 1 and "amount" in q.shared:
        raise ValueError("shared")
    if (
        len(operands) == 1
        and len(q.alternatives) > 1
        and "amount" in q.shared
        and q.family == "transfer"
        and q.fact == "total"
        and not all(
            {"direction", "channel"} & m.fields.keys() or m.ref for m in q.alternatives
        )
    ):
        raise ValueError("duplicates")
