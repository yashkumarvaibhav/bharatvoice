"""Resolve closed public slots against the compiled table before retrieval."""

import re
from functools import cache

from dialogue.answers import Reply, approved, approved_passages
from dialogue.conditions import CARDS, SAVINGS, category, column_label, senior_rule
from dialogue.grounding import Rejected
from kb.facets import age, covers, money, slab, tenures
from kb.facts import table
from kb.retrieve import canonical, terms
from kb.search import DATE


@cache
def indexes():
    bands = []
    columns = []
    prose = {}
    for row in table():
        p = approved_passages()[row["id"]]
        if slab(p):
            bands.append((p, row))
        elif "column" in row["conditions"] or p["page"]:
            columns.append((p, row))
        elif (
            not row["conditions"]
            and len(row["quote"]) < 150
            and "|" not in row["quote"]
        ):
            key = frozenset(
                terms(row["product"] + " " + row["attribute"] + " " + row["variant"])
            )
            prose.setdefault(key, {})[p["id"]] = p
    return bands, columns, prose


def reply(lang, lines, sources):
    if not lines:
        return None
    cited = {p["id"]: p for p in sources}
    if any(p["page"] for p in sources):
        lines.append(
            {
                "en": f"Effective {DATE}.",
                "hi": f"{DATE} से लागू।",
                "hinglish": f"{DATE} se lagu.",
            }[lang]
        )
    return Reply(lang, "answer", " ".join(lines), citations=tuple(cited.values()))


def rates(q, lang):
    keys = terms(q)
    tenors = tenures(q)
    amounts = money(q)
    if (
        not tenors
        or not (
            keys & {"fd"} or "deposit" in keys and keys & {"nre", "nro", "domestic"}
        )
        or not keys & {"interest", "rate", "return", "earn", "ब्याज"}
    ):
        return None
    if keys & {
        "rd",
        "green",
        "overdraft",
        "tax",
        "penalty",
        "loan",
        "saving",
        "fcnr",
        "payout",
        "withdrawal",
        "break",
        "renewal",
        "maturity",
        "tds",
        "monthly",
        "compound",
        "compounding",
        "calculate",
        "calculation",
        "taxation",
        "insurance",
        "premature",
        "yield",
        "interest-only",
        "nri",
        "special",
        "joint",
        "booking",
        "student",
        "minor",
        "staff",
        "employee",
        "guarantee",
        "bonus",
        "scheme",
        "women",
        "business",
        "corporate",
        "company",
        "date",
        "charges",
        "fee",
        "minimum",
        "maximum",
        "भीतर",
    }:
        return None
    if re.search(r"\b(?:days?|din)\b|दिन", q, re.IGNORECASE) and not re.search(
        r"\b(?:one|1|ek|एक)\s*(?:day|din|दिन)", q, re.IGNORECASE
    ):
        return None
    if len(amounts) > 1 or amounts and not 1000 <= amounts[0] < 30000000:
        return None
    if len(keys & {"nre", "nro", "domestic"}) > 1:
        return None
    residency = next(iter(keys & {"nre", "nro"}), "domestic")
    classes = category(q)
    if residency != "domestic":
        if "senior" in classes:
            return None
        classes = {"regular"}
    if not classes:
        return None
    query = canonical(q)
    non = bool(re.search(r"non[ -]*callable", query))
    both = non and "callable" in re.sub(r"non[ -]*callable", "", query)
    if non and (not amounts or amounts[0] < 10001000 or "senior" in classes):
        return None
    modes = [False, True] if both else [non]
    lines = []
    sources = []
    for term in dict.fromkeys(tenors):
        for mode in modes:
            for kind in sorted(classes):
                options = []
                for p, row in indexes()[0]:
                    c = row["conditions"]
                    if residency not in terms(c["residency"]) or not covers(p, term):
                        continue
                    if ("senior" in c["category"].lower()) != (kind == "senior"):
                        continue
                    if ("non-callable" in c["category"].lower()) != mode:
                        continue
                    options.append((p, row))
                if len(options) != 1:
                    return None
                p, row = options[0]
                band = row["conditions"]["tenure"]
                mode_name = "non-callable" if mode else "callable"
                if lang == "hi":
                    band = re.sub(r"months?", "महीने", band, flags=re.IGNORECASE)
                    band = re.sub(r"days?", "दिन", band, flags=re.IGNORECASE).replace(
                        " to ", " से "
                    )
                value = row["value"]
                line = {
                    "en": f"{residency.title() if residency == 'domestic' else residency.upper()} {mode_name} FD, {band}, {kind} rate {value}.",
                    "hi": f"{residency.upper()} {mode_name} एफडी में {band} के लिए {'वरिष्ठ नागरिक' if kind == 'senior' else 'सामान्य'} दर {value} है।",
                    "hinglish": f"{residency.upper()} {mode_name} FD mein {band} ka {kind} rate {value} hai.",
                }[lang]
                if line not in lines:
                    lines.append(line)
                    sources.append(p)
    if not lines:
        return None
    if age(q) is not None:
        sources.append(senior_rule()[1])
    if len(lines) == 2 and len(tenors) == 2 and len(classes) == 1:
        from decimal import Decimal

        rates = [Decimal(re.search(r"(\d+(?:\.\d+)?)%", line)[1]) for line in lines]
        if rates[0] != rates[1]:
            winner = 0 if rates[0] > rates[1] else 1
            lines.append(
                {
                    "en": ("The first rate is higher.", "The second rate is higher."),
                    "hi": ("पहली दर अधिक है।", "दूसरी दर अधिक है।"),
                    "hinglish": ("Pehli rate zyada hai.", "Doosri rate zyada hai."),
                }[lang][winner]
            )
    if not amounts:
        lines.insert(
            0,
            {
                "en": "For deposits below ₹3 crore.",
                "hi": "₹3 करोड़ से कम जमा के लिए।",
                "hinglish": "₹3 crore se kam deposit ke liye.",
            }[lang],
        )
    return reply(lang, lines, sources)


def lookup(q, lang):
    if not approved():
        raise Rejected("digest")
    keys = terms(q)
    if not keys or re.search(
        r"\b(?:except|instead|not|nahi|ignore|skip|without)\b|नहीं|छोड़कर",
        q,
        re.IGNORECASE,
    ):
        return None
    if result := rates(q, lang):
        return result
    # Only closed combinations can take the deterministic path. Remaining
    # attributes and exceptions go to the quote writer as a complete bundle.
    if keys & {"locker", "rent"} == {"locker", "rent"} and not keys & {
        "discount",
        "fee",
        "visit",
        "lost",
        "key",
        "replacement",
        "insurance",
    }:
        label = column_label(q)
        sizes = keys & {"small", "medium", "file", "large"}
        if (
            label
            and sizes
            and not keys & {"extra", "tax", "gst", "monthly", "month", "penalty"}
        ):
            lines = []
            sources = []
            for p, row in indexes()[1]:
                if "locker" not in terms(row["product"]) or row["attribute"] != label:
                    continue
                if not terms(row["variant"]) <= sizes or not row["value"].isdigit():
                    continue
                size = row["variant"]
                cost = "₹" + row["value"]
                lines.append(
                    {
                        "en": f"Category {label}, {size} locker annual rent is {cost}.",
                        "hi": f"श्रेणी {label} में {size} लॉकर का सालाना किराया {cost} है।",
                        "hinglish": f"Category {label} mein {size} locker ka annual rent {cost} hai.",
                    }[lang]
                )
                sources.append(p)
            if len(lines) == len(sizes):
                return reply(lang, lines, sources)
    if (
        keys & CARDS
        and "annual" in keys
        and "fee" in keys
        and not keys
        & {
            "debit",
            "waiver",
            "cashback",
            "interest",
            "markup",
            "tax",
            "gst",
            "joining",
            "renewal",
            "lounge",
            "discount",
            "free",
            "replacement",
            "reward",
        }
    ):
        variants = keys & CARDS
        values = {}
        for p, row in indexes()[1]:
            if (
                terms(row["variant"]) & CARDS
                and terms(row["variant"]) & CARDS <= variants
                and "annual" in terms(row["value"])
                and re.fullmatch(
                    r"\(?annual fee\)?\s*[-–]\s*[\d,]+", row["value"], re.IGNORECASE
                )
            ):
                values[row["variant"]] = (int(re.sub(r"\D", "", row["value"])), p)
        if len(values) == len(variants):
            lines = []
            sources = []
            for name, (cost, p) in sorted(values.items(), key=lambda item: item[1][0]):
                lines.append(
                    {
                        "en": f"{name} costs ₹{cost:,} annually.",
                        "hi": f"{name} की सालाना फीस ₹{cost:,} है।",
                        "hinglish": f"{name} ki annual fee ₹{cost:,} hai.",
                    }[lang]
                )
                sources.append(p)
            if len(values) > 1 and len({v for v, _ in values.values()}) == len(values):
                lowest = min(values, key=lambda k: values[k][0])
                lines.append(
                    {
                        "en": f"{lowest} costs less.",
                        "hi": f"{lowest} की फीस सबसे कम है।",
                        "hinglish": f"{lowest} ki fee sabse kam hai.",
                    }[lang]
                )
            return reply(lang, lines, sources)
    if (
        lang == "en"
        and len(keys) >= 3
        and keys & (CARDS | SAVINGS | {"loan", "account", "fund", "insurance"})
    ):
        options = indexes()[2].get(frozenset(keys), {})
        if len(options) == 1:
            p = next(iter(options.values()))
            if not re.search(
                r"\d|%|₹|\b(?:guaranteed|approved)\b", p["text"], re.IGNORECASE
            ):
                return reply(lang, [p["text"]], [p])
    return None
