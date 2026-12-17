"""Call-local public tariff language. Code verifies all numerical evidence."""

import re
from dataclasses import dataclass, field
from functools import cache
from typing import Literal

from pydantic import Field, StrictInt, field_validator

from app.contracts import Closed
from dialogue.conditions import senior_rule
from dialogue.numerals import Unreadable, bind, stated_age
from kb.rate_table import publication

PRODUCTS = {
    "deposit": ("fd", "fcnr"),
    "transfer": ("transfer",),
    "locker": ("locker",),
    "savings": ("savings",),
}
FACTS = {
    "deposit": {"rate", "minimum", "tenure", "difference", "highest", "availability"},
    "transfer": {"fee", "difference", "total", "cheapest", "availability"},
    "savings": {"rate", "portion", "total"},
    "locker": {"rent", "difference", "total", "cheapest", "availability"},
}
UNKNOWN = ("missing", "uncertain")


@cache
def rows(family):
    return tuple(
        r
        for r in publication()["rows"]
        if r["product"] in PRODUCTS[family]
        and (family != "savings" or r["attribute"] == "rate")
    )


@cache
def domains(family):
    result = {}
    for row in rows(family):
        for key, value in row["conditions"].items():
            if key.startswith(("amount_", "tenure_")):
                continue
            result.setdefault(key, set()).add(value)
    if family == "deposit":
        result["residency"].add("fcnr")
        result["currency"].add("inr")
    if family == "locker":
        result["attribute"] = {r["attribute"] for r in rows(family)}
    return result


def fields(family):
    extra = {
        "deposit": {"age", "tenure", "amount"},
        "transfer": {"amount", "quantity"},
        "locker": {"quantity"},
        "savings": {"amount"},
    }
    return domains(family).keys() | extra[family]


class Period(Closed):
    value: StrictInt = Field(ge=-100000, le=100000)
    unit: Literal["day", "month", "year"]

    @field_validator("unit", mode="before")
    @classmethod
    def singular(cls, unit):
        if isinstance(unit, str):
            return unit.lower().removesuffix("s")
        return unit

    def vector(self):
        return {
            "day": (0, self.value),
            "month": (self.value, 0),
            "year": (12 * self.value, 0),
        }[self.unit]


class Scope(Closed):
    @field_validator("retain", mode="before")
    @classmethod
    def wildcard(cls, retain):
        return ["*"] if retain == "*" else retain

    ref: str = Field(default="", max_length=40)
    retain: list[str] = Field(default_factory=list, max_length=10)


class Member(Scope):
    fields: dict[str, object] = Field(default_factory=dict, max_length=10)


class Query(Scope):
    family: Literal["deposit", "transfer", "locker", "savings"]
    amount_roles: dict[str, str] = Field(default_factory=dict, max_length=16)
    proposed_percentage: list[object] | None = None
    operation: Literal["new", "compare", "revise", "retain", "return_to_previous"]
    fact: str
    reset: dict[str, str] = Field(default_factory=dict, max_length=10)
    shared: dict[str, object] = Field(default_factory=dict, max_length=10)
    alternatives: list[Member] = Field(default_factory=list, max_length=8)


class Invalid(ValueError):
    """Only a schema key, never provider text."""

    def __init__(self, key="reference"):
        self.key = key
        super().__init__("invalid public query")


class Conflict(Invalid):
    """Inconsistent business conditions must go back to the caller."""


@dataclass(frozen=True)
class Term:
    months: int
    days: int

    def key(self):
        years, months = divmod(abs(self.months), 12)
        return (years * 365 + months * 30) * (-1 if self.months < 0 else 1) + self.days

    def plus(self, period):
        m, d = Period.model_validate(period).vector()
        return Term(self.months + m, self.days + d)


def duration(value, old):
    if not isinstance(value, dict):
        raise Invalid("tenure")
    if set(value) == {"add"} and isinstance(old, Term):
        result = old.plus(value["add"])
    elif set(value) == {"base", "increment"}:
        base = Period.model_validate(value["base"])
        if base.value <= 0:
            raise Invalid("tenure")
        result = Term(*base.vector()).plus(value["increment"])
    else:
        result = Term(*Period.model_validate(value).vector())
    if not 0 < result.key() <= 100000:
        raise Invalid("tenure")
    return result


def checked(
    family,
    key,
    pair,
    caller,
    old,
    *,
    wire=False,
    position=None,
    count=1,
    model_read=None,
):
    if pair in UNKNOWN:
        return pair
    if isinstance(pair, dict) and set(pair) == {"value", "evidence"}:
        pair = [pair["value"], pair["evidence"]]
    if not isinstance(pair, list) or len(pair) != 2:
        raise Invalid(key)
    value, words = pair
    if (
        not isinstance(words, str)
        or not words.strip()
        or words.casefold() not in caller.casefold()
    ):
        raise Invalid(key)
    if isinstance(value, str) and key in domains(family):
        value = value.lower()
    add = isinstance(value, dict) and "add" in value

    def normalized():
        try:
            return bind(key, caller, words, old, position, count, add)
        except Unreadable:
            if model_read is not None:
                model_read.add(key)
            return duration(value, old) if key == "tenure" else value
        except ValueError:
            raise Conflict(key) from None

    if key == "percentage":
        from decimal import Decimal

        if (
            type(value) not in (int, float, Decimal)
            or not Decimal(str(value)).is_finite()
        ):
            raise Invalid(key)
        return normalized()
    if key == "tenure":
        try:
            # Reject malformed units even if a number can be recovered.
            if isinstance(value, dict) and add:
                Period.model_validate(value["add"])
            elif isinstance(value, dict) and set(value) == {"base", "increment"}:
                Period.model_validate(value["base"])
                Period.model_validate(value["increment"])
            else:
                Period.model_validate(value)
            return normalized()
        except Conflict:
            raise
        except ValueError:
            raise Invalid(key) from None
    if key == "amount" and isinstance(value, dict):
        if (
            set(value) == {"base", "increment"}
            and all(type(x) == int for x in value.values())
            and value["base"] > 0
        ):
            value = value["base"] + value["increment"]
        elif set(value) == {"add"} and type(value["add"]) == int and type(old) == int:
            value = old + value["add"]
        else:
            raise Invalid(key)
    if key == "quantity" and isinstance(value, dict) and set(value) == {"identical"}:
        value = value["identical"]
    if key in ("amount", "age", "quantity"):
        if type(value) != int:
            raise Invalid(key)
        value = normalized()
        limit = {"age": 130, "quantity": 100, "amount": 999999999999}[key]
        if type(value) != int or not int(key != "age") <= value <= limit:
            raise Invalid(key)
    elif (
        type(value) is not (bool if key == "callable" else str)
        or value not in domains(family)[key]
    ):
        raise Invalid(key)
    return value


@dataclass(frozen=True)
class Entry:
    name: str
    query: Query
    members: tuple[dict, ...]
    first: bool
    inherited: tuple[dict[str, str], ...]
    offers: tuple[dict, ...]
    peers: tuple[str, ...] = ()
    broad: bool = False
    model_read: tuple[tuple[str, ...], ...] = ()

    def ref(self, index):
        return self.name if len(self.members) == 1 else f"{self.name}.{index + 1}"

    def confirmed(self, index):
        return {k: v for k, v in self.members[index].items() if v not in UNKNOWN}

    def uncertain(self, index):
        return sorted(k for k, v in self.members[index].items() if v == "uncertain")

    def inferred(self, index):
        age = self.members[index].get("age")
        return {"customer_category": age_category("", age)} if type(age) == int else {}

    def projection(self):
        return {
            "id": self.name,
            "fact": self.query.fact,
            "family": self.query.family,
            "inherited": list(self.inherited),
            "model_read": [list(keys) for keys in self.model_read],
            "uncertain": [self.uncertain(i) for i in range(len(self.members))],
            "inferred": [self.inferred(i) for i in range(len(self.members))],
            "stated": [
                sorted(self.confirmed(i).keys() - self.inherited[i].keys())
                for i in range(len(self.members))
            ],
            "offer": list(self.offers),
            "members": [
                {
                    k: {"months": v.months, "days": v.days}
                    if isinstance(v, Term)
                    else v
                    for k, v in m.items()
                }
                for m in self.members
            ],
        }


@dataclass
class Book:
    entries: dict[str, Entry] = field(default_factory=dict)
    serial: int = 0

    def projection(self):
        return [entry.projection() for entry in self.entries.values()]

    def member(self, family, ref):
        if not ref:
            return {}
        name, _, index = ref.partition(".")
        entry = self.entries.get(name)
        if not entry or entry.query.family != family:
            raise Invalid()
        if not index and "." not in ref and len(entry.members) == 1:
            return entry.confirmed(0)
        if index not in {str(i + 1) for i in range(len(entry.members))}:
            raise Invalid()
        return entry.confirmed(int(index) - 1)

    def prompt_state(self):
        """Name every selectable member. Never serialize evidence or private state."""
        state = []
        for entry in self.entries.values():
            obj = entry.projection()
            for i, m in enumerate(obj["members"], 1):
                m["ref"] = entry.ref(i - 1)
            state.append(obj)
        return state

    def validate_parts(self, parts, caller):
        # Validate before transport accepts a reply. Failed attempts cannot
        # create references, consume IDs or change the next prompt.
        from dialogue.repair import check_agenda

        check_agenda(parts, caller)
        trial = Book(self.entries.copy(), self.serial)
        for part in parts:
            if part.get("type") != "public":
                continue
            if "query" not in part:
                # The ordinary claim checker validates quotes after resolving
                # mapped cells. Avoid an extra, stricter preflight here.
                continue
            if part.get("claims"):
                raise Invalid("fact")
            try:
                entry = trial.resolve(part["query"], caller, wire=True)
                if any(entry.inherited):
                    # Explicit, fully stated exclusions are valid answers.
                    # A missing row after implicit carry-over merits one check.
                    from dialogue.repair import check_selection

                    check_selection(entry)
                trial.save(entry)
            except Conflict:
                continue

    def choices(self, family):
        latest = next(
            (e for e in reversed(self.entries.values()) if e.query.family == family),
            None,
        )
        if not latest:
            return {}
        choices = {
            latest.ref(i): latest.confirmed(i) for i in range(len(latest.members))
        }
        for ref in latest.peers:
            if ref.partition(".")[0] in self.entries:
                choices[ref] = self.member(family, ref)
        return choices

    @staticmethod
    def infer(choices, changes, reset):
        """Select on structured evidence only. Never break a tie using a price."""
        if not choices or "*" in reset:
            return ""
        candidates = {}
        for ref, old in choices.items():
            matches = sum(
                v == old.get(k) for k, v in changes.items() if v not in UNKNOWN
            )
            remaining = {
                k: v for k, v in old.items() if k not in changes and k not in reset
            }
            candidates[ref] = matches, remaining
        best = max(n for n, _ in candidates.values())
        tied = [(ref, rest) for ref, (n, rest) in candidates.items() if n == best]
        ref, rest = tied[0]
        if any(other != rest for _, other in tied[1:]):
            raise Conflict("reference")
        return ref

    def resolve(self, raw, caller, *, wire=False):
        q = Query.model_validate(raw)
        from dialogue.operands import resolve_amounts

        try:
            resolve_amounts(q, caller)
        except ValueError as exc:
            from dialogue.repair import Violation, amount_hint

            raise Violation("amount", amount_hint(str(exc))) from None
        suggestions = set()
        if q.proposed_percentage is not None:
            # Caller suggestions are checked but cannot enter a tariff lookup.
            rate = checked(
                q.family,
                "percentage",
                q.proposed_percentage,
                caller,
                None,
                model_read=suggestions,
            )
            q.proposed_percentage = [rate, q.proposed_percentage[1]]
        if q.family == "deposit":
            try:
                age = stated_age(caller)
            except ValueError:
                raise Conflict("age") from None
            if (
                age is not None
                and not any("age" in m.fields for m in q.alternatives)
                and q.shared.get("age", "missing") in UNKNOWN
            ):
                q.shared["age"] = [age, caller]
        # An explicit all-values request differs from a missing field.
        axes = [
            k
            for k, v in q.shared.items()
            if isinstance(v, list) and len(v) == 2 and v[0] == "all"
        ]
        if axes:
            if (
                len(axes) != 1
                or q.alternatives
                or q.fact in ("total", "minimum", "tenure")
            ):
                raise Invalid()
            axis = axes[0]
            domain = domains(q.family).get(axis, ())
            if not 2 <= len(domain) <= 3:
                raise Conflict(axis if domain else "fact")
            shared = q.shared.copy()
            _, words = shared.pop(axis)
            q = q.model_copy(
                update={
                    "shared": shared,
                    "alternatives": [
                        Member(fields={axis: [v, words]}) for v in sorted(domain)
                    ],
                }
            )
        if q.fact not in FACTS[q.family]:
            raise Invalid("fact")
        if (
            q.operation == "compare"
            and len(q.alternatives) < 2
            or q.fact in ("difference", "cheapest", "highest")
            and len(q.alternatives) < 2
        ):
            raise Invalid()
        if q.operation == "new" and (
            q.ref or q.retain or any(m.ref or m.retain for m in q.alternatives)
        ):
            raise Invalid()
        if q.operation in ("retain", "return_to_previous") and (
            q.shared or any(m.fields for m in q.alternatives)
        ):
            raise Invalid()
        if q.ref:
            self.member(q.family, q.ref)
        if q.operation == "revise" and not (
            q.shared or any(m.fields for m in q.alternatives)
        ):
            raise Invalid()
        if q.retain and any(m.retain and m.retain != q.retain for m in q.alternatives):
            raise Invalid()
        if len(q.alternatives) > 1 and "quantity" in q.shared:
            # Each alternative must own its repeats. A shared count might
            # just be the number of alternatives.
            count = (
                checked(
                    q.family, "quantity", q.shared["quantity"], caller, None, wire=wire
                )
                if "quantity" in fields(q.family)
                else None
            )
            if count != 1:
                raise Invalid("repeat")
        choices = self.choices(q.family)
        reset = set(q.reset)
        if reset and (
            not choices
            or not (reset == {"*"} or reset <= fields(q.family))
            or any(
                not span.strip() or span.casefold() not in caller.casefold()
                for span in q.reset.values()
            )
        ):
            raise Invalid()
        members, inherited, offers, readings = [], [], [], []
        allow_offer = not reset
        residence = (
            published_residencies(caller)
            if q.family in ("deposit", "savings")
            else set()
        )
        if (
            wire
            and choices
            and reset & {"*", "residency"}
            and not residence
            and not re.search(
                r"reset|start over|unrelated|forget|ignore|नए सिरे|भूल|naya|bhool",
                caller,
                re.IGNORECASE,
            )
        ):
            # A short change is not a reset, even if the model proposes one.
            reset -= {"*", "residency"}
            allow_offer = not reset
        peers = ()
        for index, m in enumerate(q.alternatives or [Member()]):

            def ordering(k, m=m, index=index):
                return (
                    {"position": index, "count": len(q.alternatives)}
                    if k in m.fields
                    else {}
                )

            if m.ref and q.ref and m.ref != q.ref or m.fields.keys() & q.shared.keys():
                raise Invalid()
            ref = m.ref or q.ref
            keep = m.retain or q.retain
            changes = q.shared | m.fields
            if q.operation in ("retain", "return_to_previous") and not ref:
                raise Invalid()
            if not changes.keys() <= fields(q.family) or len(set(keep)) != len(keep):
                raise Invalid()
            # Missing is an omission. Uncertainty explicitly supersedes history.
            changes = {k: v for k, v in changes.items() if v != "missing"}
            if (
                len(residence) == 1
                and "residency" not in m.fields
                and changes.get("residency") != "uncertain"
            ):
                stated = next(iter(residence))
                changes["residency"] = [stated, caller]
            if (
                q.family == "deposit"
                and not q.alternatives
                and explicit_noncallable(caller)
            ):
                changes["callable"] = [False, caller]
            if (
                wire
                and not residence
                and choices
                and not reset
                and all(
                    old.get("residency") in ("nro", "nre", "fcnr")
                    for old in choices.values()
                )
                and changes.get("residency") != "uncertain"
            ):
                changes.pop("residency", None)
            if not ref and len(choices) > 1:
                # Resolve absolute fields before selecting a member. Relative
                # expressions require an explicit base when several are live.
                if any(
                    isinstance(pair, list)
                    and pair
                    and isinstance(pair[0], dict)
                    and "add" in pair[0]
                    for pair in changes.values()
                ):
                    raise Conflict("reference")
                absolute = {
                    k: checked(q.family, k, v, caller, None, wire=wire, **ordering(k))
                    for k, v in changes.items()
                }
                ref = self.infer(choices, absolute, reset)
            if not ref and choices and "*" not in reset:
                ref = next(iter(choices))
            old = self.member(q.family, ref)
            if wire and old and not residence and not reset:
                if old.get("residency") == "fcnr":
                    if changes.get("currency") != "uncertain" and not re.search(
                        r"\b(?:inr|eur|usd|gbp|cad|rupees?|dollars?|euros?|pounds?)\b|₹|रुप|डॉलर|यूरो",
                        caller,
                        re.IGNORECASE,
                    ):
                        changes.pop("currency", None)
                    # FCNR has neither an age column nor a callable column.
                    for k, pattern in (
                        ("customer_category", r"regular|senior|सामान्य|वरिष्ठ"),
                        ("callable", r"callable|withdraw|निकाल|कॉलेबल"),
                    ):
                        if not re.search(pattern, caller, re.IGNORECASE):
                            changes.pop(k, None)
                if (
                    old.get("callable") is False
                    and changes.get("callable") != "uncertain"
                    and not re.search(
                        r"callable|withdraw|निकाल|कॉलेबल|निकासी", caller, re.IGNORECASE
                    )
                ):
                    changes.pop("callable", None)
            if keep and (
                not ref
                or keep != ["*"]
                and (
                    not set(keep) <= old.keys() or set(keep) & (changes.keys() | reset)
                )
            ):
                raise Invalid()
            if "*" in reset:
                old = {}
            if ref:
                prior, _, ordinal = ref.partition(".")
                source = self.entries[prior]
                allow_offer &= source.first
                # Carry a block on defaults, never an uncertain value as evidence.
                if "*" not in reset:
                    for key in source.uncertain(int(ordinal or 1) - 1):
                        if key not in reset:
                            changes.setdefault(key, "uncertain")
            if len(residence) > 1 and (
                "residency" not in changes or not q.alternatives
            ):
                raise Conflict("residency")
            if (
                "residency" in changes
                and residence
                and changes["residency"] != "uncertain"
            ):
                stated = checked(
                    q.family, "residency", changes["residency"], caller, None
                )
                if stated not in residence:
                    raise Conflict("residency")
                if old.get("residency") != stated and "fcnr" in (
                    stated,
                    old.get("residency"),
                ):
                    old = {
                        k: v
                        for k, v in old.items()
                        if k
                        not in (
                            "currency",
                            "age",
                            "customer_category",
                            "callable",
                            "amount",
                        )
                    }
            elif (
                wire
                and "residency" in old
                and "residency" in changes
                and changes["residency"] != "uncertain"
            ):
                # An unsupported domestic default cannot displace the caller's product.
                changes.pop("residency")
            copied = old.keys() - changes.keys() - reset
            # Age and customer category are alternative representations of
            # one condition. Check contradictions stated together below.
            if "age" in changes:
                copied.discard("customer_category")
            if "customer_category" in changes:
                copied.discard("age")
            model_read = suggestions.copy()
            if ref and source.model_read:
                model_read.update(
                    copied.intersection(source.model_read[int(ordinal or 1) - 1])
                )
            values = {k: old[k] for k in copied}
            for k, pair in changes.items():
                values[k] = checked(
                    q.family,
                    k,
                    pair,
                    caller,
                    old.get(k) if k not in reset else None,
                    wire=wire,
                    model_read=model_read,
                    **ordering(k),
                )
            # No implicit single item in an aggregate. A missing count on
            # a priced total is a failed proposal, never a unit-price total.
            if (
                q.fact == "total"
                and q.family in ("locker", "transfer")
                and len(q.alternatives) < 2
                and "quantity" not in values
                and values.get("direction") != "inward"
            ):
                raise Invalid("quantity")
            inherited.append({k: ref for k in sorted(copied)})
            # Two independent fully specified requests can both be live.
            # A revision, selection or reset instead focuses the new result.
            if (
                q.operation == "new"
                and not q.alternatives
                and not reset
                and old
                and not (copied - {"attribute"})
                and any(k in old and old[k] != v for k, v in values.items())
            ):
                peers = tuple(choices)
            age = values.get("age")
            category = values.get("customer_category")
            derived = age_category(caller, age) if type(age) == int else None
            if (
                type(age) == int
                and category not in (None, "missing")
                and category != derived
            ):
                raise Conflict("customer_category")
            currency = values.get("currency")
            residency = values.get("residency")
            if (
                currency
                and currency not in UNKNOWN
                and residency
                and residency not in UNKNOWN
                and (currency == "inr") == (residency == "fcnr")
            ):
                raise Conflict("currency")
            if q.family == "locker" and "attribute" not in values:
                values["attribute"] = "rent"
            readings.append(tuple(sorted(model_read)))
            members.append(values)
            offers.append({})
        if (
            allow_offer
            and q.family == "deposit"
            and q.fact not in ("minimum", "tenure")
        ):
            from dialogue.material import first_offers

            offers = first_offers(q, members)
        return Entry(
            f"{q.family}_{self.serial + 1}",
            q,
            tuple(members),
            allow_offer,
            tuple(inherited),
            tuple(offers),
            peers,
            bool(axes),
            tuple(readings),
        )

    def save(self, entry):
        self.serial += 1
        self.entries[entry.name] = entry
        if len(self.entries) > 12:
            # Keep the newest member group per family even in long calls.
            latest = {e.query.family: e.name for e in self.entries.values()}
            self.entries.pop(next(k for k in self.entries if k not in latest.values()))


@cache
def source_ids():
    return {
        r["source_passages"][0]
        for family in PRODUCTS
        if family != "savings"
        for r in rows(family)
    }


@cache
def incremental_ids():
    return {r["id"] for r in rows("savings")}


@cache
def incremental_sources():
    return {pid for r in rows("savings") for pid in r["source_passages"]}


def without_cells(evidence):
    """Hide query-only price rows in the compact and comparison directories."""
    return "\n".join(
        line
        for line in evidence.split("\n")
        if line.partition(" ")[0].strip("[]") not in source_ids()
    )


def legacy_claim(part):
    return part.get("_requires_query", False) or any(
        (c.get("passage_id") or c.get("row_id", "").partition(":")[0]) in source_ids()
        for c in part.get("claims", [])
    )


@cache
def instructions():
    schema = []
    for family in PRODUCTS:
        choices = domains(family)
        names = [
            k
            + (
                "=" + "/".join(str(v).lower() for v in sorted(choices[k]))
                if k in choices
                else ""
            )
            for k in sorted(fields(family))
        ]
        schema.append(
            f"{family}: facts {'/'.join(sorted(FACTS[family]))}. Fields {', '.join(names)}."
        )
    return (
        """
MANDATORY exception to directory, default and claims rules. The full tariff for fixed deposits (FD, NRE, NRO, FCNR), NEFT/RTGS/IMPS charges and locker annual rent and savings interest by portion is available to code even when absent here. For these public lookups ONLY, including follow-ups, output one public part per calculation with query instead of claims. Never supply their row IDs, prices, assumptions or prose. Do not use this for personal reads, other products or general policies.
{"question":"exact caller span","type":"public","query":{"family":"transfer","operation":"new","fact":"fee","shared":{"channel":["neft","NEFT"],"direction":["outward","send"],"amount":[80000,"80 thousand"]}}}
"""
        + "\n".join(schema)
        + """
Only when asked for every option, put ["all","exact evidence"] on the varying query field. For a small set of tariff claims, set part scope to occurrence or variant and select each cell.
Use exactly one of these operation strings: new, compare, revise, retain, return_to_previous. Put operation INSIDE query, not on the part. A comparison is ONE query, even if requesting a total. Include the exact part question.
Quote the COMPLETE number including currency, scale, units and both parts of a duration. Every shared or alternative field is [typed_value,"exact contiguous words copied from current caller"] or the string "uncertain" or "missing". Omit absent fields entirely. Do not fill defaults yourself. Always emit the partial query even if fields are missing. Code alone decides which fields need clarification. Never infer quantity from the number of alternatives. Speak no secrets. Use lower-case enums, JSON boolean callable (true allows early withdrawal, false waives it), integer age OR customer_category, amounts as whole units per transaction/deposit (lakh=100000, crore=10000000), quantity value {"identical":N} for N identical items (N is a positive integer). For a single-member total you MUST include quantity with the caller's count evidence. Use fee or rent for unit prices. FCNR needs residency fcnr and currency, no category/callable. Tenure value is {"value":2,"unit":"year"} (day/month/year singular), or {"base":{"value":6,"unit":"month"},"increment":{"value":2,"unit":"day"}}. Never calculate.
Use operation new for independent requests. For compare put common fields in shared and all members in order in alternatives e.g. [{"fields":{"direction":["inward","receive"]}},{"fields":{"direction":["outward","send"]}}]. Do not repeat shared keys. Use fact difference for differences, total for combined or repeated charges, cheapest for lowest cost.
For revise (including clarifications) set ref to prior public query ID, retain:["*"] for unchanged fields or list specific names, put only changes in shared. Within-turn amounts can use {"base":500,"increment":1}. Relative amount value {"add":-500}, relative tenure value {"add":{"value":1,"unit":"month"}}. Use retain or return_to_previous operations for unchanged references. Select one member with .1, .2 etc e.g. "deposit_1.2". Use the exact ref printed beside the selected member. No new evidence is required for retained fields. Never copy previous values into changes. Relative changes use the prior ref. All tenure objects are INSIDE the value/evidence pair. If a phrase spans multiple fields, a single continuous caller quote covering the phrase is valid for each. Never invent a ref.
Short follow-ups in ANY language change only the stated field. Keep the entire earlier member by ref, even if the caller omits the product name. Only explicit resets use reset:{"amount":"ignore the amount"} or reset:{"*":"unrelated request"} with exact caller words. Never assume a reset. If the choice is unclear omit ref, code asks.
Different amounts, tenures, locker sizes or categories ALWAYS mean separate alternatives, even in one sentence or the same fee band. Never count them as repetitions. Keep quantity inside its own member, never shared across alternatives. Use savings with amount=full hypothetical balance for incremental or top portion interest, residency domestic for Ivy, nre or nro as stated. Use fact total for actual interest payable. Never give savings interest via a claim.
Example queries (illustrative only):
{"family":"deposit","operation":"new","fact":"rate","shared":{"tenure":[{"value":8,"unit":"month"},"eight months"]}}
{"family":"deposit","operation":"revise","fact":"rate","ref":"deposit_2","retain":["*"],"shared":{"tenure":[{"add":{"value":2,"unit":"day"}},"two more days"]}}
{"family":"transfer","operation":"retain","ref":"transfer_4.2","fact":"fee"}
{"family":"transfer","operation":"compare","fact":"total","alternatives":[{"ref":"transfer_4.1","retain":["*"]},{"ref":"transfer_4.3","retain":["*"]}]}
{"family":"deposit","operation":"revise","ref":"deposit_1","retain":["*"],"fact":"rate","shared":{"tenure":[{"value":28,"unit":"month"},"28 महीने"]}}
{"family":"locker","operation":"revise","ref":"locker_2","retain":["*"],"fact":"rent","shared":{"location_category":["b","ab category B"]}}
{"family":"transfer","operation":"revise","ref":"transfer_3","retain":["*"],"fact":"fee","shared":{"amount":[45000,"forty five thousand"]}}
{"family":"transfer","operation":"compare","fact":"total","shared":{"channel":["imps","IMPS"],"direction":["outward","send"]},"alternatives":[{"fields":{"amount":[9000,"9,000"]}},{"fields":{"amount":[12500,"12,500"]}}]}
{"family":"transfer","operation":"new","fact":"total","shared":{"quantity":[{"identical":3},"three times"],"amount":[6000,"6000 each"],"channel":["neft","NEFT"],"direction":["outward","send"]}}
For two tenures e.g. 6 और 9 महीने, use alternatives [{"fields":{"tenure":[{"value":6,"unit":"month"},"6"]}},{"fields":{"tenure":[{"value":9,"unit":"month"},"9 महीने"]}}].
Keep every expressed condition, even for incomplete queries. Sending (भेजना, bhejna) is outward, receiving is inward. Count words in any language qualify as repeat evidence for identical items. A size and a branch category are independent dimensions. For coordinated lists use the exact individual words as evidence.
{"family":"locker","operation":"new","fact":"total","shared":{"quantity":[{"identical":5},"पाँच"],"size":["medium","मध्यम"],"location_category":["d","श्रेणी डी"]}}
{"family":"transfer","operation":"new","fact":"total","shared":{"direction":["outward","भेजूँ"],"quantity":[{"identical":2},"दो बार"],"amount":[30000,"तीस हज़ार"]}}
{"family":"locker","operation":"compare","fact":"difference","shared":{"location_category":["a","category A"]},"alternatives":[{"fields":{"size":["medium","medium"]}},{"fields":{"size":["extra large","extra large"]}}]}
When selecting an earlier member unchanged, use retain for the current selection, return_to_previous to go back. Never issue a price claim for these queries.
"""
    )


def age_category(text, age):
    """Check independently stated category even when omitted from a proposal."""

    expected = "senior" if age >= senior_rule()[0] else "regular"
    regular = re.search(
        r"\b(?:regular|general|ordinary|non[- ]senior|samanya)\b|सामान्य|रेगुलर",
        text,
        re.IGNORECASE,
    )
    senior = re.search(
        r"\b(?:senior|varishth\w*)\b|वरिष्ठ|सीनियर",
        re.sub(r"non[- ]senior", "", text, flags=re.IGNORECASE),
        re.IGNORECASE,
    )
    if regular and expected == "senior" or senior and expected == "regular":
        raise Conflict("customer_category")
    return expected


def published_residencies(text):
    names = {
        "fcnr": r"\bfcnr\b|एफ\s*सी\s*एन\s*आर",
        "nre": r"\bnre\b|एन\s*आर\s*ई",
        "nro": r"\bnro\b|एन\s*आर\s*ओ",
        "domestic": r"\bdomestic\b|घरेलू",
    }
    return {
        name
        for name, pattern in names.items()
        if re.search(pattern, text, re.IGNORECASE)
    }


def explicit_noncallable(text):
    """A stated withdrawal restriction cannot become an ordinary callable quote."""
    pattern = r"\b(?:non[ -]?callable|no early withdrawal|without premature withdrawal)\b|नॉन[ -]?कॉलेबल|गैर[ -]?कॉलेबल"
    return bool(
        re.search(pattern, text, re.IGNORECASE)
        and not re.search(
            r"\bcallable\b|कॉलेबल",
            re.sub(pattern, "", text, flags=re.IGNORECASE),
            re.IGNORECASE,
        )
    )
