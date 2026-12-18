"""Call-local public tariff language. Validate proposed fields against caller evidence."""

import re
from dataclasses import dataclass, field
from decimal import Decimal
from functools import cache
from typing import Literal

from pydantic import Field, StrictInt, field_validator

from app.contracts import Closed
from dialogue.conditions import senior_rule
from dialogue.quantities import caller_age, number_words
from kb import rate_slots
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


def read_number(key, words):
    """Only replace absolute values when the entire span has one reading."""
    text = rate_slots.digits(number_words(words))
    if key == "amount":
        return amount_value(text)
    if key == "tenure":
        if re.fullmatch(
            "पौने दो|paune do|सवा|sawa|sava|डेढ़|dedh|ढाई|dhai",
            words.strip(),
            re.IGNORECASE,
        ):
            text = rate_slots.digits(
                words.strip() + " saal" if words.isascii() else words.strip() + " साल"
            )
        rate_slots.duration(text)  # Check for leftover words and duplicate units.
        parts = {
            u: Decimal(n)
            for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*(year|month|day)\b", text)
        }
        return Term(
            int(parts.get("year", 0) * 12 + parts.get("month", 0)),
            int(parts.get("day", 0)),
        )
    if key == "age":
        match = re.fullmatch(
            r"(?:(?:aged?|उम्र|आयु|umar|umr)\s*)?(\d+)(?:\s*year(?: old| के| की| का| ke| ki| ka)?)?",
            text,
        )
    else:
        if text in ("twice", "thrice"):
            return 2 if text == "twice" else 3
        match = re.fullmatch(
            r"(\d+)(?:\s*(?:times?|बार|baar|bar|transfers?|lockers?|transactions?))?",
            text,
        )
    return int(match[1]) if match else None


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
        # Normalize a stated fractional period before the integer-only check.
        # Keep the provider's shape and unit checks, including invalid-unit retries.
        if isinstance(value, dict) and "add" not in value:
            try:
                term = read_number(key, words)
                if 0 < term.key() <= 100000:
                    if type(value.get("value")) in (int, float):
                        Period.model_validate(value | {"value": term.key()})
                    else:
                        duration(value, old)
                    return term
            except ValueError:
                pass
        try:
            return duration(value, old)
        except ValueError:
            raise Invalid(key) from None
    relative = isinstance(value, dict) and "add" in value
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
        if not relative:
            try:
                read = read_number(key, words)
                if read is not None and int(key != "age") <= read <= limit:
                    value = read
            except ValueError:
                pass
        if type(value) != int or not int(key != "age") <= value <= limit:
            raise Invalid(key)
    elif (
        type(value) is not (bool if key == "callable" else str)
        or value not in domains(family)[key]
    ):
        raise Invalid(key)
    return value


# Keep additive scales together. A separately named principal starts a new operand.
INCREMENT = (
    r"(?:\s+(?:and|aur|और|plus|(?:से|se)(?=\s+\d+\s+(?:(?:rupees?|rupaya|rupaye)\s+)?(?:zyada|ज़?्यादा|अधिक)))\s+|\s*\+\s*)"
    r"(?P<increment>\d{1,2})\b(?!\s*(?:lakh|crore|thousand|hundred|k|year|month|day|times?|baar|बार)\b)"
    r"(?:\s*(?:rupees?|rupaya|rupaye))?(?:\s+(?:more|zyada|ज़?्यादा|अधिक))?"
)
MONEY = re.compile(
    r"(?P<base>(?:₹\s*|\b(?:rs\.?|inr)\s*)?\d+(?:\.\d+)?"
    r"(?:\s*(?:crore|lakh|thousand|hundred|k)\b(?:\s+\d+(?:\.\d+)?)?)*"
    r"(?:\s*rupees?\b)?)"
    rf"(?:{INCREMENT})?"
)


def amount_value(text):
    match = MONEY.fullmatch(text)
    if match and match["increment"]:
        return rate_slots.amount(match["base"]) + int(match["increment"])
    return rate_slots.amount(text)


REPEAT = re.compile(
    r"\b(?:twice|thrice|\d+\s*(?:times?|baar|bar|बार|(?:outgoing |incoming )?(?:imps |neft |rtgs )?(?:transactions?|transfers?|payments?|लेनदेन)))\b"
)


# These describe a requested rate, unlike "ordinary domestic FD".
PUBLIC_RATE = re.compile(
    r"\b(?:non[ -]?senior|general[ -]?public|(?:regular|general|normal) (?:customer|rate|interest))\b"
    r"|(?:सामान्य|आम) (?:जनता|ग्राहक|दर)|गैर[ -]?वरिष्ठ|नॉन[ -]?सीनियर",
    re.IGNORECASE,
)


RELATIVE_MONEY = re.compile(
    r"(?<![\d.])(?:₹\s*|(?:rs\.?|inr)\s*)?(?P<delta>\d+)\s*"
    r"(?:rupees?|rupaya|rupaye)?\s+"
    r"(?P<sign>more|less|zyada|jyada|ज़?्यादा|अधिक|kam|कम)(?![\wऀ-ॣ])"
    r"(?:\s+than\s+(?:that|this|it|the first))?"
)


def relative_transfer(caller, book):
    """A lone money delta revises one unambiguous public transfer."""
    text = rate_slots.digits(number_words(caller)).casefold()
    match = RELATIVE_MONEY.search(text)
    if not match or re.search(r"\d", text[: match.start()] + text[match.end() :]):
        return None
    if re.search(
        r"\b(?:more|less) than (?!that\b|this\b|it\b)|\b(?:points?|percent|days?|months?|years?|times?|new|separate)\b|%|अलग",
        text,
    ):
        return None
    if not re.search(r"₹|rupee|rupay|\binr\b|\brs\b", match[0]):
        return None
    choices = book.choices("transfer")
    if len(choices) != 1:
        return None
    ref, old = next(iter(choices.items()))
    if not old.get("amount") or re.search(
        r"\b(?:fd|deposit|loan|card|locker|savings?)\b", text
    ):
        return None
    if set(re.findall(r"\b(?:imps|neft|rtgs)\b", text)) - {old.get("channel")}:
        return None
    delta = int(match["delta"])
    if match["sign"] in ("less", "kam", "कम"):
        delta = -delta
    return {
        "family": "transfer",
        "operation": "revise",
        "ref": ref,
        "fact": "fee",
        "retain": ["*"],
        "shared": {"amount": [{"add": delta}, caller]},
    }


def principals(text, transfer):
    # Split off a relative operand before MONEY can absorb "and one rupee"
    # as an additive scale or read the delta as a standalone principal.
    relative = None
    if transfer:
        # Keep a separately named small transfer out of the additive scale.
        text = re.sub(
            r"(?:\b(?:and|aur)\b|और)(?=\s+\d+\s+rupees?\s+(?:transfer|payment|transaction))",
            " ",
            text,
        )
        for match in RELATIVE_MONEY.finditer(text):
            before = text[: match.start()]
            # An explicitly restated base after "vs" belongs to the
            # second principal (e.g. X vs X plus one).
            if (
                "than " not in match[0]
                and not re.search(
                    r"(?:उससे|इससे|usse|isse|us se|is se|then|phir|फिर)\s*$",
                    before,
                )
                and re.search(r"\d.*\b(?:vs|versus|compare)\b.*\d", before)
            ):
                continue
            # Apply the same principal filter to the suffix. A count
            # of items or fees isn't a competing monetary operand.
            if relative or principals(text[match.end() :], False):
                raise Conflict("amount")
            relative = match
        if relative:
            text = text[: relative.start()]
    amounts = []
    for match in MONEY.finditer(text):
        token = match[0]
        if match["base"].isdecimal() and (
            (
                len(match["base"]) < 3
                and (not relative or REPEAT.match(text, match.start()))
            )
            or re.match(r"\s*(?:day|month|year|%)", text[match.end() :])
        ):
            continue
        try:
            amounts.append(amount_value(token))
        except ValueError:
            continue
    if relative:
        if len(amounts) != 1:
            raise Conflict("amount")
        delta = int(relative["delta"])
        value = amounts[0] + (
            -delta if relative["sign"] in ("less", "kam", "कम") else delta
        )
        if value <= 0:
            raise Conflict("amount")
        amounts.append(value)
    return amounts


def separate_amounts(q, caller, wire):
    if q.family == "locker" or not (
        q.operation == "compare"
        or q.fact in ("total", "difference", "cheapest", "highest")
    ):
        return q
    text = rate_slots.digits(number_words(caller))
    amounts = principals(text, q.family == "transfer")
    repeated = REPEAT.search(text)
    distinct = set(amounts)
    if (
        q.family == "transfer"
        and not repeated
        and (wire or amounts)
        and (len(distinct) < 2 or len(q.alternatives) > 1)
    ):
        for member in q.alternatives or [Member()]:
            count = member.fields.get("quantity", q.shared.get("quantity"))
            if (
                count
                and count not in UNKNOWN
                and checked(q.family, "quantity", count, caller, None, wire=wire) != 1
            ):
                raise Conflict("repeat")
    if len(distinct) < 2:
        return q
    if len(q.alternatives) >= 2:
        pairs = [m.fields.get("amount") for m in q.alternatives]
        if (
            all(pairs)
            and {checked(q.family, "amount", p, caller, None) for p in pairs}
            == distinct
        ):
            return q
    if len(amounts) != 2 or len(q.alternatives) > 2:
        raise Conflict("amount")
    if (
        repeated
        and not re.search(r"transactions?|transfers?|payments?|लेनदेन", repeated[0])
    ) or any(m.ref or m.fields.keys() - {"amount", "quantity"} for m in q.alternatives):
        raise Conflict("repeat")
    if wire and "quantity" in q.shared:
        checked(q.family, "quantity", q.shared["quantity"], caller, None, wire=True)
    shared = {k: v for k, v in q.shared.items() if k not in ("amount", "quantity")}
    spans = re.split(
        r"\b(?:and|aur|versus|vs|then)\b|और|[+]|,(?!\d)", caller, flags=re.IGNORECASE
    )
    if len(spans) != 2 or not all(s.strip() for s in spans):
        spans = [caller, caller]
    alternatives = [
        Member(fields={"amount": [n, span.strip()]})
        for n, span in zip(amounts, spans, strict=True)
    ]
    return q.model_copy(
        update={"operation": "compare", "shared": shared, "alternatives": alternatives}
    )


@dataclass(frozen=True)
class Entry:
    name: str
    query: Query
    members: tuple[dict, ...]
    first: bool
    inherited: tuple[dict[str, str], ...]
    offers: tuple[dict, ...]
    peers: tuple[str, ...] = ()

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
        if any(p.get("type") == "personal" for p in parts):
            from dialogue.questions import missing_public, split

            spans = split(caller)
            substantive = [
                p
                for p in parts
                if p.get("type") == "not_in_kb" or p.get("claims") or p.get("query")
            ]
            if any(s.private for s in spans) and missing_public(spans, substantive):
                raise Invalid("coverage")
        trial = Book(self.entries.copy(), self.serial)
        for part in parts:
            if part.get("type") != "public" or "query" not in part:
                continue
            if part.get("claims"):
                raise Invalid("fact")
            try:
                trial.save(trial.resolve(part["query"], caller, wire=True))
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
        if (
            wire
            and isinstance(raw, dict)
            and raw.get("family") == "transfer"
            and not raw.get("reset")
        ):
            from dialogue.calculation import requested

            if change := relative_transfer(caller, self):
                raw = change
            # A bare comparison names only the new channel. Preserve the single
            # previous direction and amount even if the proposed refs are invalid.
            prior = self.choices("transfer")
            if (
                len(prior) == 1
                and requested(caller) == "lowest"
                and not re.search(
                    r"\d|inward|outward|send|receiv|भेज|पाने|bhej",
                    rate_slots.digits(number_words(caller)),
                )
            ):
                named = set(re.findall(r"\b(?:imps|neft|rtgs)\b", caller.casefold()))
                ref, old = next(iter(prior.items()))
                if (
                    len(named) == 1
                    and old.get("channel") in domains("transfer")["channel"] - named
                    and old.get("amount")
                    and old.get("direction")
                ):
                    raw = {
                        "family": "transfer",
                        "operation": "revise",
                        "ref": ref,
                        "fact": "fee",
                        "shared": {"channel": [named.pop(), caller]},
                    }
        q = Query.model_validate(raw)
        if (
            wire
            and q.family == "deposit"
            and not q.alternatives
            and not q.reset
            and q.fact in ("rate", "difference")
        ):
            from dialogue.coverage import day_change

            if endpoints := day_change(caller, self, q):
                q = Query.model_validate(endpoints)
        q = separate_amounts(q, caller, wire)
        if wire and q.family == "transfer" and not q.alternatives and not q.reset:
            from dialogue.calculation import requested

            previous = self.choices("transfer")
            if (
                requested(caller) == "lowest"
                and len(previous) == 1
                and "channel" in q.shared
            ):
                ref, old = next(iter(previous.items()))
                channel = checked(
                    "transfer", "channel", q.shared["channel"], caller, None
                )
                if (
                    old.get("channel")
                    and old["channel"] != channel
                    and channel not in UNKNOWN
                ):
                    shared = q.shared.copy()
                    change = shared.pop("channel")
                    q = q.model_copy(
                        update={
                            "operation": "compare",
                            "ref": ref,
                            "retain": [],
                            "fact": "cheapest",
                            "shared": shared,
                            "alternatives": [
                                Member(),
                                Member(fields={"channel": change}),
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
        choices = self.choices(q.family)
        if (
            q.family == "deposit"
            and q.operation == "new"
            and choices
            and not q.alternatives
            and not q.reset
            and {k for k, v in q.shared.items() if v != "missing"}
            <= {"tenure", "amount", "customer_category", "age"}
            and any(v != "missing" for v in q.shared.values())
        ):
            # The latest single deposit precedes any older comparison peers.
            ref = next(iter(choices))
            previous = choices[ref].get("residency")
            if "." not in ref and previous in ("fcnr", "nre", "nro"):
                text = rate_slots.digits(caller).replace("एफसीएनआर", "fcnr")
                named = set(re.findall(r"\b(?:domestic|nre|nro|fcnr)\b", text))
                if not named or named == {previous}:
                    q = q.model_copy(
                        update={"operation": "revise", "ref": q.ref or ref}
                    )
                elif len(named) == 1:
                    # A named product switch must not carry a foreign principal
                    # or foreign currency into a new domestic offer.
                    product = named.pop()
                    q = q.model_copy(
                        update={"shared": q.shared | {"residency": [product, caller]}}
                    )
                    if "fcnr" in (product, previous):
                        choices = {}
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
        stated_age = (
            # A Hindi "N saal ki FD" states a tenure, not the depositor's age.
            caller_age(
                re.sub(
                    r"(?:saal ki|साल की)\s*(?:fd|एफडी|जमा)",
                    "",
                    caller,
                    flags=re.IGNORECASE,
                )
            )
            if q.family == "deposit" and q.fact == "rate" and len(q.alternatives) <= 1
            else None
        )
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
            # A default proposed on a short revision cannot replace a named deposit.
            if (
                q.family == "deposit"
                and (
                    old.get("residency") in ("nre", "nro", "fcnr")
                    or old.get("currency") in ("usd", "eur", "gbp", "cad")
                )
                and (
                    wire
                    or re.search(
                        r"\d|senior|regular|वरिष्ठ|सामान्य",
                        rate_slots.digits(number_words(caller)),
                    )
                )
                and not reset & {"*", "residency", "currency"}
                and changes.keys() & {"tenure", "amount", "customer_category", "age"}
                and not re.search(
                    r"\b(?:domestic|nre|nro|fcnr)\b|एफसीएनआर",
                    rate_slots.digits(caller),
                )
            ):
                for k, default in (("residency", "domestic"), ("currency", "inr")):
                    if (
                        k in changes
                        and checked(q.family, k, changes[k], caller, None) == default
                    ):
                        changes.pop(k)
                if old.get("residency") == "fcnr":
                    # Published FCNR rows have no customer category.
                    changes.pop("customer_category", None)
            if (
                stated_age is not None
                and 0 <= stated_age <= 130
                and ("age" not in changes or changes["age"] == "uncertain")
                and not re.search(
                    r"\b(?:fcnr|usd|eur|cad|gbp)\b|एफसीएनआर", caller, re.IGNORECASE
                )
                and old.get("residency") != "fcnr"
            ):
                changes["age"] = [stated_age, caller]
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
            if len(q.alternatives) > 1 and "amount" in m.fields and not m.ref:
                copied.discard("quantity")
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
            if type(age) == int:
                derived = "senior" if age >= senior_rule()[0] else "regular"
                if (
                    stated_age is not None
                    or "age" in changes
                    and (wire or str(age) in rate_slots.digits(number_words(caller)))
                ) and not PUBLIC_RATE.search(caller):
                    values["customer_category"] = derived
                if values.setdefault("customer_category", derived) != derived:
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
For fixed-deposit queries (FD, NRE, NRO or FCNR), use fact:"tenure" for the permitted duration, term or period, including its minimum or maximum, and fact:"minimum" only for the minimum monetary deposit. When duration is supplied as a condition for a rate, keep fact:"rate" and put the duration in the tenure field. Recurring deposits (RD) are not fixed-deposit queries.
Use exactly one of these operation strings: new, compare, revise, retain, return_to_previous. Put operation INSIDE query, not on the part. A comparison is ONE query, even if requesting a total. Include the exact part question.
Every shared or alternative field is [typed_value,"exact contiguous words copied from current caller"] or the string "uncertain" or "missing". Omit absent fields entirely. Do not fill defaults yourself. Always emit the partial query even if fields are missing. Code alone decides which fields need clarification. Never infer quantity from the number of alternatives. Speak no secrets. Use lower-case enums, JSON boolean callable (true allows early withdrawal, false waives it), integer age OR customer_category, amounts as whole units per transaction/deposit (lakh=100000, crore=10000000), quantity value {"identical":N} for N identical items (N is a positive integer). For a single-member total you MUST include quantity with the caller's count evidence. Use fee or rent for unit prices. FCNR needs residency fcnr and currency, no category/callable. Tenure value is {"value":2,"unit":"year"} (day/month/year singular), or {"base":{"value":6,"unit":"month"},"increment":{"value":2,"unit":"day"}}. Never calculate.
Use operation new for independent requests. For compare put common fields in shared and all members in order in alternatives e.g. [{"fields":{"direction":["inward","receive"]}},{"fields":{"direction":["outward","send"]}}]. Do not repeat shared keys. Use fact difference for differences, total for combined or repeated charges, cheapest for lowest cost.
For revise (including clarifications) set ref to prior public query ID, retain:["*"] for unchanged fields or list specific names, put only changes in shared. Within-turn amounts can use {"base":500,"increment":1}. Relative amount value {"add":-500}, relative tenure value {"add":{"value":1,"unit":"month"}}. Use retain or return_to_previous operations for unchanged references. Select one member with .1, .2 etc e.g. "deposit_1.2". Use the exact ref printed beside the selected member. No new evidence is required for retained fields. Never copy previous values into changes. Relative changes use the prior ref. All tenure objects are INSIDE the value/evidence pair. If a phrase spans multiple fields, a single continuous caller quote covering the phrase is valid for each. Never invent a ref.
Short follow-ups in ANY language change only the stated field. Keep the entire earlier member by ref, even if the caller omits the product name. Only explicit resets use reset:{"amount":"ignore the amount"} or reset:{"*":"unrelated request"} with exact caller words. Never assume a reset. If the choice is unclear omit ref, code asks.
Different amounts, tenures, locker sizes or categories ALWAYS mean separate alternatives, even in one sentence or the same fee band. Never count them as repetitions. Keep quantity inside its own member, never shared across alternatives. Use savings with amount=full hypothetical balance for incremental or top portion interest, residency domestic for Ivy, nre or nro as stated. Use fact total for actual interest payable. Never give savings interest via a claim.
Example queries (illustrative only):
{"family":"transfer","operation":"compare","fact":"total","shared":{"channel":["imps","IMPS"],"direction":["outward","send"]},"alternatives":[{"fields":{"amount":[8000,"₹8,000"]}},{"fields":{"amount":[10001,"₹10,001"]}}]}
After USD FCNR deposit_1, "aur teen saal?" → {"family":"deposit","operation":"revise","ref":"deposit_1","retain":["*"],"fact":"rate","shared":{"tenure":[{"value":3,"unit":"year"},"teen saal"]}}
{"family":"deposit","operation":"new","fact":"rate","shared":{"tenure":[{"value":30,"unit":"month"},"ढाई साल"]}}
{"family":"deposit","operation":"new","fact":"rate","shared":{"age":[67,"67 years old"]}}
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
