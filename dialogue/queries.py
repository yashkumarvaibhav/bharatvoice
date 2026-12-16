"""Call-local public tariff language. Only the writer interprets caller words."""

from dataclasses import dataclass, field
from functools import cache
from typing import Literal

from pydantic import Field, StrictInt

from app.contracts import Closed
from dialogue.conditions import senior_rule
from kb.rate_table import publication

PRODUCTS = {"deposit": ("fd", "fcnr"), "transfer": ("transfer",), "locker": ("locker",)}
FACTS = {
    "deposit": {"rate", "minimum", "tenure", "difference", "highest", "availability"},
    "transfer": {"fee", "difference", "total", "cheapest", "availability"},
    "locker": {"rent", "difference", "total", "cheapest", "availability"},
}
UNKNOWN = ("missing", "uncertain")


@cache
def rows(family):
    return tuple(r for r in publication()["rows"] if r["product"] in PRODUCTS[family])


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
    }
    return domains(family).keys() | extra[family]


class Period(Closed):
    value: StrictInt = Field(ge=-100000, le=100000)
    unit: Literal["day", "month", "year"]

    def vector(self):
        return {
            "day": (0, self.value),
            "month": (self.value, 0),
            "year": (12 * self.value, 0),
        }[self.unit]


class Scope(Closed):
    ref: str = Field(default="", max_length=40)
    retain: list[str] = Field(default_factory=list, max_length=10)


class Member(Scope):
    fields: dict[str, object] = Field(default_factory=dict, max_length=10)


class Query(Scope):
    family: Literal["deposit", "transfer", "locker"]
    operation: Literal["new", "compare", "revise", "retain", "return_to_previous"]
    fact: str
    shared: dict[str, object] = Field(default_factory=dict, max_length=10)
    alternatives: list[Member] = Field(default_factory=list, max_length=8)


class Invalid(ValueError):
    """Only a schema key, never provider text."""

    def __init__(self, key="reference"):
        self.key = key
        super().__init__("invalid public query")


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


def checked(family, key, pair, caller, old):
    if pair in UNKNOWN:
        return pair
    if not isinstance(pair, list) or len(pair) != 2:
        raise Invalid(key)
    value, words = pair
    if (
        not isinstance(words, str)
        or not words.strip()
        or words.casefold() not in caller.casefold()
    ):
        raise Invalid(key)
    if key == "tenure":
        try:
            return duration(value, old)
        except ValueError:
            raise Invalid(key) from None
    if key == "amount" and isinstance(value, dict):
        if set(value) != {"add"} or type(value["add"]) != int or type(old) != int:
            raise Invalid(key)
        value = old + value["add"]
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

    def projection(self):
        return {
            "id": self.name,
            "fact": self.query.fact,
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
            return entry.members[0]
        if index not in {str(i + 1) for i in range(len(entry.members))}:
            raise Invalid()
        return entry.members[int(index) - 1]

    def resolve(self, raw, caller):
        q = Query.model_validate(raw)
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
        members = []
        for m in q.alternatives or [Member()]:
            if m.ref and q.ref and m.ref != q.ref or m.fields.keys() & q.shared.keys():
                raise Invalid()
            ref = m.ref or q.ref
            old = self.member(q.family, ref)
            keep = m.retain or q.retain
            changes = q.shared | m.fields
            if q.operation in ("revise", "retain", "return_to_previous") and not ref:
                raise Invalid()
            if not changes.keys() <= fields(q.family) or (keep and not ref):
                raise Invalid()
            if ref and not keep and q.operation in ("retain", "return_to_previous"):
                keep = ["*"]
            if keep == ["*"]:
                keep = old.keys() - changes.keys()
            if not set(keep) <= old.keys() or set(keep) & changes.keys():
                raise Invalid()
            values = {k: old[k] for k in keep}
            for k, pair in changes.items():
                values[k] = checked(q.family, k, pair, caller, old.get(k))
            age = values.get("age")
            category = values.get("customer_category")
            if (
                type(age) == int
                and category is not None
                and category != ("senior" if age >= senior_rule()[0] else "regular")
            ):
                raise Invalid("customer_category")
            currency = values.get("currency")
            residency = values.get("residency")
            if (
                currency
                and currency not in UNKNOWN
                and residency
                and residency not in UNKNOWN
                and (currency == "inr") == (residency == "fcnr")
            ):
                raise Invalid("currency")
            if q.family == "locker" and q.fact == "rent" and "attribute" not in values:
                values["attribute"] = "rent"
            members.append(values)
        return Entry(f"{q.family}_{self.serial + 1}", q, tuple(members))

    def save(self, entry):
        self.serial += 1
        self.entries[entry.name] = entry
        if len(self.entries) > 12:
            self.entries.pop(next(iter(self.entries)))
