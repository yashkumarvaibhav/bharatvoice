"""Call-local public tariff language. Only the writer interprets caller words."""

from dataclasses import dataclass, field
from functools import cache
from typing import Literal

from pydantic import Field, StrictInt, field_validator

from app.contracts import Closed
from dialogue.conditions import senior_rule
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


def checked(family, key, pair, caller, old, *, wire=False):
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
    if key == "tenure":
        try:
            return duration(value, old)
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
    if key == "quantity":
        if isinstance(value, dict) and set(value) == {"identical"}:
            value = value["identical"]
        elif wire and value != 1:
            # Legacy counts remain valid for trusted, typed offline fixtures.
            # A writer must explicitly identify one repeated operand.
            raise Invalid("repeat")
    if key in ("amount", "age", "quantity"):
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

    def ref(self, index):
        return self.name if len(self.members) == 1 else f"{self.name}.{index + 1}"

    def effective(self, index):
        return self.offers[index] | self.members[index]

    def projection(self):
        return {
            "id": self.name,
            "fact": self.query.fact,
            "inherited": list(self.inherited),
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
            return entry.effective(0)
        if index not in {str(i + 1) for i in range(len(entry.members))}:
            raise Invalid()
        return entry.effective(int(index) - 1)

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
        trial = Book(self.entries.copy(), self.serial)
        for part in parts:
            if part.get("type") != "public":
                continue
            strict = part.get("_strict", False)
            if "query" not in part:
                if strict:
                    from dialogue.repair import check_claims, requested_facts

                    check_claims(part.get("claims", []))
                    requested_facts(part["question"], part["claims"])
                continue
            if part.get("claims"):
                raise Invalid("fact")
            try:
                entry = trial.resolve(part["query"], caller, wire=True)
                if strict:
                    from dialogue.repair import check_selection

                    check_selection(entry)
                trial.save(entry)
            except Conflict as exc:
                # Never invite the planner to guess among caller choices.
                if strict and exc.key in ("currency", "customer_category"):
                    raise
                continue

    def choices(self, family):
        latest = next(
            (e for e in reversed(self.entries.values()) if e.query.family == family),
            None,
        )
        if not latest:
            return {}
        choices = {
            latest.ref(i): latest.effective(i) for i in range(len(latest.members))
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
        members, inherited, offers = [], [], []
        peers = ()
        for m in q.alternatives or [Member()]:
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
                    k: checked(q.family, k, v, caller, None, wire=wire)
                    for k, v in changes.items()
                }
                ref = self.infer(choices, absolute, reset)
            if not ref and choices and "*" not in reset:
                ref = next(iter(choices))
            old = self.member(q.family, ref)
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
            copied = old.keys() - changes.keys() - reset
            # Age and customer category are alternative representations of
            # one condition. Check contradictions stated together below.
            if "age" in changes:
                copied.discard("customer_category")
            if "customer_category" in changes:
                copied.discard("age")
            values = {k: old[k] for k in copied}
            for k, pair in changes.items():
                values[k] = checked(
                    q.family,
                    k,
                    pair,
                    caller,
                    old.get(k) if k not in reset else None,
                    wire=wire,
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
            if (
                type(age) == int
                and category not in (None, "missing")
                and category != ("senior" if age >= senior_rule()[0] else "regular")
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
            if ref:
                name, _, index = ref.partition(".")
                prior_offer = self.entries[name].offers[int(index or 1) - 1]
                offer = {k: values.pop(k) for k in prior_offer.keys() & copied}
            else:
                offer = {}
            members.append(values)
            offers.append(offer)
        if (
            not choices
            and q.family == "deposit"
            and q.fact not in ("minimum", "tenure")
        ):
            from dialogue.material import first_offers

            offers = first_offers(q, members)
        return Entry(
            f"{q.family}_{self.serial + 1}",
            q,
            tuple(members),
            not choices,
            tuple(inherited),
            tuple(offers),
            peers,
            bool(axes),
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
    return any(
        (c.get("passage_id") or c.get("row_id", "").partition(":")[0]) in source_ids()
        for c in part.get("claims", [])
    )


@cache
def instructions():
    return """Use Lookup for FD/FCNR rates and terms, transfer charges, locker rent and incremental savings interest even without directory rows. Emit a partial Lookup even when details are missing. Code will ask. Omit unstated conditions. When public query state is empty use request {"new":[conditions]} or {"compare":[{"new":[conditions]},{"new":[conditions]}]}. No references on a first query. Use exact caller evidence per field. Reset only on explicit instruction (* clears a topic). For a revision use {"revise":"exact prior ref","changes":[changed conditions]}. Copy common conditions into each new alternative. Never infer a count from the number of alternatives. Use integer amounts per item, age or customer_category, boolean callable, tenure {value,unit} or {base,increment}. For relative changes use {add:delta}. Use quantity {identical:N} only for identical repeats. Use fact total for combined charges, difference for subtraction. Include count for a single priced total. For savings give the full hypothetical amount and stated schedule.
deposit: residency domestic/nre/nro/fcnr, currency inr/usd/eur/gbp/cad, customer_category regular/senior. transfer: channel imps/rtgs/neft, direction outward/inward. locker: size small/medium/large/extra large/file, location_category a/b/c/d.
Directory notation P # 1 ... / 2 ... means row_id P:1 or P:2. For broad options use scope naming the varying field and all requested row IDs. In a Lookup use value "all" for that field only when the caller requests every option.
EN “NRE for a year” → new deposit rate, residency nre, tenure 1 year.
HI “अब अठारह महीने?” → revise deposit_1, tenure 18 months.
Mix “Ab ek din aur” → revise deposit_2, tenure add 1 day.
EN “Send 9000 and 12000 via IMPS” → compare transfer total, outward imps for both, two alternatives with amount 9000 and 12000.
HI “तीन बार बीस हज़ार भेजूँ” → transfer total, outward, amount 20000, quantity {identical:3}.
Mix “B mein medium aur large ka farak?” → compare locker difference, location_category b on both, sizes medium and large.
"""
