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
        m = member if entry.first else entry.effective(i)
        selection = lookup(q.family, q.fact, m, first=entry.first)
        if selection.applicable:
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


def detail(exc):
    if isinstance(exc, Violation):
        return exc.detail
    if isinstance(exc, Invalid) and exc.key == "reference":
        return "Invalid prior reference or comparison. With empty history use new for one item or compare with at least two new items. Otherwise select a printed member reference."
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
            "request",
            "new",
            "changes",
            "compare",
            "revise",
            "retain",
            "return_to_previous",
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


def check_claims(claims):
    from dialogue.answers import approved_passages
    from dialogue.bound import index
    from dialogue.cache_checks import literal

    for c in claims:
        if "row_id" in c:
            if c["row_id"] not in index()[0]:
                raise Violation(
                    "row",
                    "Unknown tariff cell. Select a published row or identify the missing topic.",
                )
        else:
            p = approved_passages().get(c["passage_id"])
            if (
                not p
                or not c["quote"].strip()
                or literal(c["quote"]) not in literal(p["text"])
            ):
                raise Violation(
                    "quote",
                    "Passage or exact contiguous quote not found. Check the original KB text.",
                )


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
                q.get(k) != other.get(k) for k in ("family", "fact", "ref", "reset")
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
                if ref != next_ref or not m.keys() <= n.keys():
                    return False
                for k, v in m.items():
                    if (
                        isinstance(v, list)
                        and v
                        and (not isinstance(n[k], list) or not n[k] or n[k][0] != v[0])
                    ):
                        return False
    return True


def check_agenda(parts, caller):
    """Require a public disposition for each part of a mixed information turn."""
    from dialogue.questions import split
    from dialogue.routing import general_charge

    personal = [p for p in parts if p["type"] == "personal"]
    if not personal:
        return
    spans = split(caller)
    if len(spans) == 1 and general_charge(caller) and len(parts) == 1:
        raise Violation(
            "coverage",
            "General product charges are public. Use a query, cited evidence or an unsupported topic.",
        )
    if len(spans) > 1 and any(s.private and not general_charge(s.text) for s in spans):
        for s in spans:
            if s.private and not general_charge(s.text):
                continue
            words = set(s.text.casefold().split())
            if not any(
                words & set(p["question"].casefold().split())
                for p in parts
                if p["type"] == "not_in_kb"
                or p["type"] == "public"
                and (p.get("query") or p.get("claims"))
            ):
                raise Violation(
                    "coverage",
                    "A public part is missing or unresolved. Include its evidence or a partial Lookup alongside the personal intent. Do not ask for verification.",
                )


def requested_facts(question, claims):
    """Look for material units in cited evidence, never in model prices."""
    import re

    from dialogue.answers import approved_passages
    from dialogue.bound import index

    texts = []
    for claim in claims:
        if "row_id" in claim:
            r = index()[0].get(claim["row_id"])
            if r:
                texts.append(r["display_text"])
        else:
            texts.append(approved_passages()[claim["passage_id"]]["text"])
    source = " ".join(texts).lower()
    for name, asked, required in [
        ("percentage", r"percent(?:age)?|प्रतिशत|फ़?ीसदी|%", r"%|percent"),
        (
            "cap",
            r"\b(?:cap|capped|ceiling|upper limit)\b|अधिकतम|ऊपरी सीमा",
            r"max(?:imum)?|up to|cap|ceiling|limit",
        ),
    ]:
        if re.search(asked, question.lower()) and not re.search(required, source):
            raise Violation(
                "coverage",
                f"Evidence is missing the requested {name}. Supply all applicable claims or identify the missing part.",
            )
