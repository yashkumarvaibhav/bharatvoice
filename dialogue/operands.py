"""Request-local operands. Construct only from privacy-cleared public text."""

import re

from dialogue.number_roles import FEE
from dialogue.numerals import integer, relative, scan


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
        re.search(rf"{FEE}(?: is| was| of| hai| kya| क्या| था| है)?$", left)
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
For money, map AMOUNT_n in query.amount_roles to principal, transaction, proposed_fee, base, increment, replacement, comparison, threshold or context. Limits and examples are context, never operands. Use the reference string directly as the amount field instead of a pair. Never use a proposed_fee as a principal. For base plus increment use {"base":"AMOUNT_1","increment":"AMOUNT_2"}. For a relative change use "amount":{"add":"AMOUNT_1"} with role increment. Never rewrite an existing base. For two transfers use alternatives [{"fields":{"amount":"AMOUNT_1"}},{"fields":{"amount":"AMOUNT_2"}}] even for equal values. One occurrence repeated N times needs one amount and quantity [{"identical":N},"exact count and unit"]."""
    )


CONTEXT = {"threshold", "context", "example", "limit", "proposed_fee"}
BOUNDARY = re.compile(
    r"(?:\b(?:above|beyond|over|threshold|limit|ceiling|cap|slab|example|e\.g\.|say|maan lo|upar|se upar)|उदाहरण|सीमा|मान लो|ऊपर)\s*(?:of|is|at|है|की|का|:)?\s*$",
    re.IGNORECASE,
)
AFTER = re.compile(
    r"\s*(?:se (?:upar|oopar)|से (?:ऊपर|अधिक)|की सीमा|ki limit|threshold|slab|ceiling|limit|for example)",
    re.IGNORECASE,
)


def context_only(text, item):
    return (
        is_fee(text, item)
        or BOUNDARY.search(text[: item.start])
        or AFTER.match(text[item.end :])
    )


def refs_for_span(text, words, items):
    """A truncated literal can still name one occurrence without proving its scale."""
    spans = [m.span() for m in re.finditer(re.escape(words), text, re.IGNORECASE)]
    return [
        k for k, n in items.items() if any(a < n.end and n.start < b for a, b in spans)
    ]


def resolve_amounts(q, text):
    """Bind only required operands. Context amounts must never enter arithmetic."""
    if q.family == "locker":
        return
    items = directory(text)
    roles = q.amount_roles
    slots = [
        s
        for s in [q.shared, *(m.fields for m in q.alternatives)]
        if s.get("amount") not in (None, "missing", "uncertain")
    ]
    aggregate = (
        q.fact in ("total", "difference", "highest", "cheapest")
        or q.operation == "compare"
        or len(q.alternatives) > 1
        or any("quantity" in m for m in [q.shared, *(a.fields for a in q.alternatives)])
    )
    if not slots and not aggregate:
        return
    ignored = {
        k for k, n in items.items() if context_only(text, n) or roles.get(k) in CONTEXT
    }
    active = {k: v for k, v in items.items() if k not in ignored}
    if not aggregate and len(slots) == 1 and len(active) == 1 and ignored:
        # With one principal and context, the principal owns the lookup.
        # Never treat a proposed fee or a threshold as a second operand.
        only = next(iter(active))
        pair = slots[0]["amount"]
        if isinstance(pair, str) and pair in ignored:
            slots[0]["amount"] = only
        elif isinstance(pair, list) and len(pair) == 2 and isinstance(pair[1], str):
            mentioned = refs_for_span(text, pair[1], items)
            if pair[1] in ignored or mentioned and all(k in ignored for k in mentioned):
                slots[0]["amount"] = only
    used = []

    def take(ref):
        if not isinstance(ref, str) or ref not in active or ref in used:
            raise ValueError("operand")
        used.append(ref)
        return active[ref]

    for fields in slots:
        value = fields["amount"]
        if isinstance(value, dict) and set(value) == {"value", "evidence"}:
            value = [value["value"], value["evidence"]]
        if isinstance(value, list) and len(value) == 2 and isinstance(value[1], str):
            proposed, words = value
            if words in items:
                value = words
            elif isinstance(proposed, str) and proposed.startswith("AMOUNT_"):
                if (
                    not words.strip()
                    or words.casefold() not in text.casefold()
                    or proposed not in refs_for_span(text, words, items)
                ):
                    raise ValueError("span")
                value = proposed
            elif isinstance(proposed, dict) and any(
                isinstance(n, str) and n.startswith("AMOUNT_")
                for n in proposed.values()
            ):
                value = proposed
            else:
                refs = refs_for_span(text, words, items)
                matches = [ref for ref in refs if ref in active]
                if refs and not matches:
                    raise ValueError("context")
                if (
                    len(matches) == 2
                    and len(slots) == 1
                    and relative(text)
                    and re.search(
                        r"\b(?:by|se|plus|minus)\b|से|\+", words, re.IGNORECASE
                    )
                ):
                    for ref in matches:
                        take(ref)
                elif matches:
                    options = [k for k in matches if k not in used]
                    if not options:
                        raise ValueError("duplicate")
                    if len(options) > 1 and len(slots) == 1:
                        principals = [
                            k
                            for k in options
                            if roles.get(k)
                            in ("principal", "transaction", "replacement")
                        ]
                        if len(principals) != 1:
                            raise ValueError("ambiguous")
                        options = principals
                    item = take(options[0])
                    if len(refs) > 1:
                        fields["amount"] = [proposed, item.span(text)]
                # Unknown words stay literal for model-read provenance.
                continue
        if isinstance(value, str):
            item = take(value)
            n = integer(item.value)
            if roles.get(value) == "increment" and relative(text):
                fields["amount"] = [{"add": relative(text) * n}, item.span(text)]
            else:
                fields["amount"] = [n, item.span(text)]
        elif isinstance(value, dict) and set(value) in ({"add"}, {"base", "increment"}):
            direction = relative(text)
            if not direction:
                raise ValueError("offset")
            if "base" in value:
                base = take(value["base"])
                delta = take(value["increment"])
                fields["amount"] = [
                    {
                        "base": integer(base.value),
                        "increment": direction * integer(delta.value),
                    },
                    text[base.start : delta.end],
                ]
            else:
                delta = take(value["add"])
                fields["amount"] = [
                    {"add": direction * integer(delta.value)},
                    delta.span(text),
                ]
        else:
            raise ValueError("amount")
    if aggregate and used != list(active):
        raise ValueError("incomplete")
    if (
        len(active) == 1
        and len(q.alternatives) > 1
        and "amount" in q.shared
        and q.family == "transfer"
        and q.fact == "total"
        and not all(
            {"direction", "channel"} & m.fields.keys() or m.ref for m in q.alternatives
        )
    ):
        raise ValueError("duplicates")
