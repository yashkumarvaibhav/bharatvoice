"""One bounded correction of an uncommitted SIMULATED plan."""

from pydantic import ValidationError

from dialogue.queries import Invalid, Term


class Violation(Invalid):
    """A closed diagnostic built from validated public conditions only."""

    def __init__(self, key, detail):
        self.detail = detail
        super().__init__(key)


def check_selection(entry):
    from dialogue.material import lookup

    q = entry.query
    if q.family == "savings":
        return
    for i, member in enumerate(entry.members):
        m = member
        selection = lookup(q.family, q.fact, m, first=entry.first)
        if selection.applicable or selection.question:
            continue
        labels = []
        for k, v in sorted(m.items()):
            if isinstance(v, Term):
                v = f"{v.months} months {v.days} days"
            if k == "callable" and isinstance(v, bool):
                v = "callable" if v else "non-callable"
            labels.append(f"{k}={v}")
        raise Violation(
            "no_row",
            f"No published {q.family} {q.fact} row for option {i + 1} ({', '.join(labels)}). Check retained fields. Keep the request unchanged if the combination really is unavailable.",
        )


def amount_hint(reason):
    issue = {
        "span": "Copy the literal caller span associated with the reference.",
        "operand": "Use each available transaction reference once, excluding proposed fees and thresholds.",
        "incomplete": "Include all transaction operands for a comparison, total or repeat.",
        "duplicate": "The same occurrence cannot fund two distinct operands.",
        "duplicates": "A repeated transaction needs explicit identical quantity and count evidence.",
        "context": "A proposed fee, threshold or limit cannot supply the principal.",
        "offset": "An increment requires a stated direction and a base.",
        "ambiguous": "Identify which listed amount is principal and which is context.",
    }.get(reason, "Use a typed amount or a reference.")
    return (
        issue + ' Use "amount":"AMOUNT_1" or {"add":"AMOUNT_1"} for a relative change.'
    )


def detail(exc):
    import json

    from dialogue.grounding import Rejected

    if isinstance(exc, json.JSONDecodeError):
        return "Incomplete or malformed JSON. Return one JSON object with a nonempty parts array."
    if isinstance(exc, Rejected):
        return {
            "parts": "Provide one to twelve parts in the parts array.",
            "type": "Choose a permitted part type for each item.",
            "scope": "Choose a supported scope or omit it.",
            "claim": "Each prose claim needs passage_id, quote and say.",
            "row": "Supply a string row_id using the current F handle.",
            "empty": "An answered public part needs a query or supported claims.",
            "part": "Each part needs a literal question and valid status.",
        }.get(str(exc), "Rebuild the public part and claim structure.")
    if (
        isinstance(exc, KeyError)
        and exc.args
        and exc.args[0] in ("parts", "question", "quote", "say", "passage_id", "row_id")
    ):
        return f"Required field {exc.args[0]} is absent."

    if isinstance(exc, Violation):
        return exc.detail
    if isinstance(exc, Invalid) and exc.key in (
        "evidence",
        "cell",
        "tenure",
        "residency",
        "reference",
        "quantity",
    ):
        return {
            "evidence": "Unknown or stale evidence. Copy the current F cell or P passage handle including its suffix.",
            "cell": "A tariff cell is ambiguous or incompatible. Select its explicit F handle, never the first cell by default.",
            "tenure": "Use a typed tenure with day, month or year, and base plus increment for compound terms.",
            "residency": "Keep the stated deposit product or inherit residency by reference.",
            "reference": "Use only a printed prior reference of the same family, or new without a reference.",
            "quantity": "Provide quantity with the caller's count for a single total. Never infer a repeat from distinct amounts.",
        }[exc.key]
    if isinstance(exc, Invalid) and exc.key == "amount":
        return (
            'Invalid amount. Use query.amount_roles covering every listed reference, e.g. {"AMOUNT_1":"principal"}. '
            'Use "amount":"AMOUNT_1" directly in shared or fields, no value pair. Use transaction for transfers, proposed_fee only for quoted fees, '
            'increment for {"add":"AMOUNT_1"} and replacement for a change to a new amount.'
        )
    if isinstance(exc, Invalid):
        return f"Invalid or inconsistent query field: {exc.key}. Check the enum, reference and exact caller evidence."
    if isinstance(exc, ValidationError):
        # Union errors can include model-supplied keys. Emit only known
        # schema locations, never values or provider error strings.
        keys = {
            "parts",
            "type",
            "answer",
            "question",
            "intent",
            "topic",
            "options",
            "clarify",
            "claims",
            "passage_id",
            "quote",
            "say",
            "row_id",
            "operation",
            "scope",
            "family",
            "fact",
            "ref",
            "shared",
            "fields",
            "name",
            "value",
            "evidence",
            "unit",
            "alternatives",
            "reset",
        }
        first = min(
            exc.errors(include_input=False, include_context=False),
            key=lambda e: len(e["loc"]),
        )
        path = ".".join(str(k) for k in first["loc"] if k in keys or isinstance(k, int))
        return f"Schema error at {path or 'parts'} ({first['type']}). Supply the required typed fields."
    return "The parts or claim structure did not match the schema."


def preserves(old, new):
    """A correction may not silently change task or discard published conditions."""
    if len(old["parts"]) != len(new["parts"]):
        return False
    for a, b in zip(old["parts"], new["parts"], strict=True):
        if a["type"] != b["type"] or a.get("intent") != b.get("intent"):
            return False
        if a.get("query"):
            q = a["query"]
            other = b.get("query") or {}
            if any(
                q.get(k) != other.get(k)
                for k in ("family", "fact", "ref", "reset", "operation", "amount_roles")
            ):
                return False

            def members(query):
                for member in query.get("alternatives") or [{}]:
                    yield (
                        member.get("ref", ""),
                        query.get("shared", {}) | member.get("fields", {}),
                    )

            before, after = list(members(q)), list(members(other))
            if len(before) != len(after):
                return False
            for (ref, m), (next_ref, n) in zip(before, after, strict=True):
                if ref != next_ref or m.keys() != n.keys():
                    return False
                for k, v in m.items():
                    if not isinstance(v, list) and v != n[k]:
                        return False
                    if (
                        isinstance(v, list)
                        and v
                        and (not isinstance(n[k], list) or not n[k] or n[k][0] != v[0])
                    ):
                        return False
    return True


def check_agenda(parts, caller):
    """Do not let an unresolved public part disappear behind verification."""
    from dialogue.questions import split

    if not any(p["type"] == "personal" for p in parts):
        return
    spans = split(caller)
    if len(spans) < 2 or not any(s.private for s in spans):
        return
    for span in spans:
        if span.private:
            continue
        if not any(
            p["type"] in ("public", "not_in_kb")
            and (p["type"] == "not_in_kb" or p.get("claims") or p.get("query"))
            and set(span.text.casefold().split())
            & set(p["question"].casefold().split())
            for p in parts
        ):
            raise Violation(
                "coverage",
                "A public part is missing or unresolved. Supply evidence or a partial query alongside the personal intent. Never ask for verification.",
            )
