"""Closed selection on a reviewed SIMULATED publication. No fuzzy nearest row."""

import hashlib
import json
import re
from functools import cache, lru_cache

from dialogue.answers import DIGEST, KB, approved
from kb.phrasing import normalise
from kb.rate_slots import amount, callable_mode, category, direction, duration
from kb.retrieve import canonical

PIN = "4537ab4a090109780daa59ad6e0c2282bdd31fd51df6d2dc8b10607f6637c00a"


@cache
def publication():
    raw = KB.with_name("rate_table.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("unreviewed tariff publication")
    data = json.loads(raw)
    if data["kb_sha256"] != DIGEST:
        raise ValueError("stale tariff publication")
    return data


@cache
def table_sources():
    return {p for r in publication()["rows"] for p in r["source_passages"]}


def tabular(p):
    return bool(
        p["page"]
        or p["id"] in table_sources()
        or re.search(
            r"[%₹]|\b(?:Rs\.?|INR)\s*\d|\b(?:charges?|fees?|limits?|minimum balance|AMB|AQB)\b.*(?:\d|nil|free|zero|waived)",
            p["text"],
            re.IGNORECASE,
        )
    )


@cache
def menu():
    index = {}
    for row in publication()["rows"]:
        key = (row["family"], row["product"], row["attribute"])
        index.setdefault(key, set()).add(row["variant"])
    return "\n".join(
        " / ".join((*key, ", ".join(sorted(names)))).rstrip(" /")
        for key, names in sorted(index.items())
    )


@lru_cache(maxsize=512)
def key(s):
    text = canonical(s).casefold()
    text = re.sub(r"\bau\b|\b(?:cards?|accounts?|loans?)\b", " ", text)
    return " ".join(text.replace(" & ", "&").strip(" .").split())


ATTRS = {
    "interest": "rate",
    "interest rate": "rate",
    "fd rate": "rate",
    "interest rates": "rate",
    "processing": "processing fee",
    "processing charges": "processing fee",
    "processing charge": "processing fee",
    "annual fees": "annual fee",
    "annual charges": "annual fee",
    "annual": "annual fee",
    "annual rent": "rent",
    "locker rent": "rent",
    "replacement": "replacement fee",
    "card replacement": "replacement fee",
    "replacement charge": "replacement fee",
    "foreign currency markup": "markup",
    "forex markup": "markup",
    "cross currency markup": "markup",
    "currency markup": "markup",
    "minimum amount": "minimum deposit",
    "minimum installment": "minimum deposit",
    "minimum investment": "minimum deposit",
    "balance requirement": "minimum balance",
    "required balance": "minimum balance",
    "amb": "minimum balance",
    "aqb": "minimum balance",
    "transfer fee": "fee",
    "charges": "fee",
    "charge": "fee",
    "cash advance fee": "cash advance",
    "late payment fee": "late payment",
    "late payment charges": "late payment",
    "emi conversion fee": "emi conversion",
    "documentation fee": "documentation charges",
    "administration fee": "administration charges",
    "senior uplift": "uplift",
    "additional interest": "uplift",
    "foreclosure fee": "foreclosure",
    "foreclosure charges": "foreclosure",
    "loan amount": "limit",
    "loan limit": "limit",
    "overlimit charges": "overlimit",
    "joining": "joining fee",
    "monthly": "monthly fee",
}
PRODUCTS = {
    "fixed deposit": "fd",
    "recurring deposit": "rd",
    "fcnr (b)": "fcnr",
    "fcnr deposit": "fcnr",
    "saving": "savings",
    "savings bank": "savings",
    "current account": "current",
    "home loan": "home",
    "housing": "home",
    "loan against property": "lap",
    "education": "educational",
    "tractor": "tractor/ farm equipment",
    "commercial vehicle": "commercial vehicle & const",
    "money transfer": "transfer",
    "demand draft": "draft",
    "outstation cheque collection": "cheque collection",
    "planet first": "planet first fd",
    "overdraft": "overdraft against fd",
}
FAMILIES = {
    "loans": "loan",
    "deposits": "deposit",
    "accounts": "account",
    "savings": "account",
    "fd": "deposit",
    "credit card": "credit",
    "debit card": "debit",
    "lockers": "locker",
    "payments": "payment",
    "transfer": "payment",
}
PARSERS = {
    "amount": amount,
    "tenure": duration,
    "customer_category": category,
    "age": category,
    "callable": callable_mode,
    "direction": direction,
}
ALIASES = {
    "category": "customer_category",
    "callability": "callable",
    "duration": "tenure",
    "branch": "location_category",
    "location": "location_category",
    "locker_size": "size",
    "vehicle_type": "vehicle",
    "deposit_amount": "amount",
    "tenure_days": "tenure",
    "tenure_months": "tenure",
    "customer_age": "age",
    "age_years": "age",
    "account_variant": "variant",
    "branch_category": "location_category",
    "customer_type": "customer_category",
    "callable_status": "callable",
    "transfer_direction": "direction",
    "transfer_amount": "amount",
    "vehicle_condition": "vehicle",
    "car_type": "vehicle",
    "transaction_number": "occurrence",
    "account_type": "variant",
}


def normalize(slots, previous=None):
    if not isinstance(slots, dict) or not isinstance(slots.get("conditions", {}), dict):
        raise TypeError("slot structure")
    supplied = {k: v for k, v in slots.items() if k != "conditions"} | slots.get(
        "conditions", {}
    )
    case = dict(previous or {})
    if case and slots.get("family"):
        family = canonical(str(slots["family"]))
        if case.get("family") != FAMILIES.get(family, family):
            case.clear()
    for name, value in supplied.items():
        if value in (None, "", "unspecified", "unknown"):
            continue
        if not isinstance(value, (str, int, float)) or len(str(value)) > 140:
            raise ValueError("slot")
        field = ALIASES.get(name, name)
        v = canonical(str(value)).strip().lower()
        if field in PARSERS:
            if name in {"tenure_days", "tenure_months"}:
                value = f"{value} {name.split('_')[1]}"
            case["customer_category" if field == "age" else field] = PARSERS[field](
                value
            )
        elif field == "family":
            case[field] = FAMILIES.get(v, v)
        elif field == "product":
            v = key(v)
            if v in {"neft", "imps", "rtgs"}:
                case["channel"] = v
                v = "transfer"
            if v in {"credit", "debit"}:
                case["family"] = v
            case[field] = key(PRODUCTS.get(v, v))
        elif field == "attribute":
            name = str(value).lower().strip()
            v = normalise(name)
            case[field] = ATTRS.get(name, ATTRS.get(v, name))
            if name in ("शुल्क", "फीस", "charges", "fees"):
                case[field] = "fee"
            if name in ("ब्याज", "दर", "ब्याज दर"):
                case[field] = "rate"
        elif field == "variant":
            case[field] = key(v)
        elif field == "occurrence":
            if re.search(r"first|1 ?st|pehl|पहल|^1$", v):
                case[field] = "first"
            elif re.search(
                r"second|later|subsequent|next|renew|after|दूसर|dus|doos|onwards|2 ?nd|^2$",
                v,
            ):
                case[field] = "later"
            else:
                raise ValueError("occurrence")
        elif field == "currency":
            case[field] = {
                "us dollars": "usd",
                "dollars": "usd",
                "canadian dollars": "cad",
                "pounds": "gbp",
                "euros": "eur",
            }.get(v, v)
        elif field == "vehicle":
            tags = set(v.split()) & {"new", "used"}
            if len(tags) != 1:
                raise ValueError("vehicle condition")
            case[field] = tags.pop()
        elif field in {
            "residency",
            "channel",
            "size",
            "location_category",
            "rate_type",
            "period",
        }:
            case[field] = re.sub(
                r"^(?:category|branch|class) | (?:branch|category|citizen|fd)$", "", v
            )
        else:
            raise ValueError("unsupported condition")
    family = case.get("family")
    product = case.get("product", "")
    if not product:
        product = {
            "credit": "credit",
            "debit": "debit",
            "locker": "locker",
            "account": "savings",
        }.get(family, "")
    if product in {"nre fd", "nro fd", "domestic fd"}:
        case["residency"], product = product.split()
    if product == "fd" and case.get("variant") in {"nre", "nro", "domestic"}:
        case["residency"] = case.pop("variant")
    if product in {"fd", "fcnr", "rd"} and case.get("variant") == product:
        case.pop("variant")
    if product in {"transfer", "cheque return"}:
        case["family"] = "payment"
        if case.get("variant") in {"neft", "imps", "rtgs"}:
            case["channel"] = case.pop("variant")
    if family == "loan" and not product and "variant" in case:
        product = case.pop("variant")
    if family == "loan":
        vehicle = re.fullmatch(r"(new|used) (.+)|(.+) (new|used)", product)
        if vehicle:
            product = vehicle[2] or vehicle[3]
            case["vehicle"] = vehicle[1] or vehicle[4]
        if case.get("variant") in {"new", "used"}:
            case["vehicle"] = case.pop("variant")
    if product == "locker" and case.get("variant") in {
        "small",
        "medium",
        "file",
        "large",
        "extra large",
    }:
        case["size"] = case.pop("variant")
    if product == "cheque return" and case.get("variant") in {
        "current",
        "overdraft",
        "cash credit",
    }:
        case["variant"] = key("Current, Overdraft Cash")
    if case.get("variant") == product:
        case.pop("variant")
    if product == "fcnr" and case.get("variant") in {"cad", "usd", "gbp", "eur"}:
        case["currency"] = case.pop("variant")
    case["product"] = product

    return case


def matches(row, case):
    c = row["conditions"]
    for name, slot in case.items():
        if name in ("family", "product", "attribute", "variant"):
            continue
        if (
            name == "currency"
            and row["product"] == "fcnr"
            and row["attribute"] == "minimum deposit"
        ):
            if slot not in {
                r["conditions"].get("currency")
                for r in publication()["rows"]
                if r["product"] == "fcnr"
            }:
                return False
            continue
        if name in ("tenure", "amount"):
            suffix = "_days" if name == "tenure" else ""
            if (
                not c.get(name + "_min" + suffix, 0)
                <= slot
                <= c.get(name + "_max" + suffix, float("inf"))
            ):
                return False
        elif (
            name == "direction" and c.get("channel") == "imps" and "direction" not in c
        ):
            if slot != "outward":
                return False
        elif name in c:
            if c[name] != slot:
                return False
        elif (
            name == "occurrence"
            and row["attribute"] in {"annual fee", "fee"}
            and not any(
                r["product"] == row["product"]
                and r["variant"] == row["variant"]
                and r["attribute"] == row["attribute"]
                and "occurrence" in r["conditions"]
                for r in publication()["rows"]
            )
        ):
            continue
        elif (
            name
            in {
                "vehicle",
                "channel",
                "occurrence",
                "currency",
                "period",
                "location_category",
                "size",
                "direction",
                "rate_type",
            }
            or row["attribute"] == "rate"
            and name in {"residency", "customer_category", "callable"}
            and row["product"] == "fd"
        ):
            return False
    return True


def select(case):
    if not approved() or not case.get("product") or not case.get("attribute"):
        return []
    rows = publication()["rows"]
    product = case["product"]
    attr = case["attribute"]
    family = case.get("family")
    candidates = [
        r
        for r in rows
        if key(r["product"]) == product and (not family or family == r["family"])
    ]
    if product == "mutual funds" and attr == "minimum deposit":
        attr = "minimum investment"
    if product == "gold" and attr == "foreclosure":
        attr = "foreclosure charges"
    if attr == "fee" and family in {"credit", "debit"}:
        attrs = {"annual fee", "monthly fee", "joining fee"}
    else:
        attrs = {attr}
    candidates = [r for r in candidates if r["attribute"] in attrs and matches(r, case)]
    variant = case.get("variant", "")
    if (
        variant
        and product == "savings"
        and attr == "rate"
        and any(key(r["variant"]) == variant and r["product"] == product for r in rows)
    ):
        variant = ""
    if variant:
        specific = [r for r in candidates if key(r["variant"]) == variant]
        if not specific and product in {"credit", "debit"}:
            # Exceptions take precedence. Only a known card can use an explicit residual tariff.
            known = {key(r["variant"]) for r in rows if key(r["product"]) == product}
            if variant in known:
                specific = [
                    r
                    for r in candidates
                    if key(r["variant"])
                    in {"other", "other variants", "all other retail", ""}
                ]
        candidates = specific
    if case.get("product") == "fd" and attr == "rate" and "amount" in case:
        minima = [
            r["value"]
            for r in rows
            if r["product"] == "fd" and r["attribute"] == "minimum deposit"
        ]
        if not minima or case["amount"] < max(minima):
            return []
    if "tenure" in case and any("tenure" in r["condition_sources"] for r in candidates):
        candidates = [r for r in candidates if "tenure" in r["condition_sources"]]
    # Collapse only exact duplicate tariffs. Distinct values for one identity stay ambiguous.
    unique = {}
    for row in candidates:
        k = (
            key(row["variant"]),
            row["attribute"],
            row["value"],
            row["unit"],
            tuple(sorted(row["conditions"].items())),
        )
        unique.setdefault(k, row)
    return list(unique.values())
