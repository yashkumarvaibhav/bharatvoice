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
    if keys & {
        "except",
        "special",
        "promotion",
        "subsidy",
        "refund",
        "airport",
        "lounge",
        "expiry",
        "sms",
        "suspend",
        "passbook",
        "nominee",
        "nomination",
        "late",
        "quota",
        "staff",
        "employee",
        "point",
        "पॉइंट",
        "खत्म",
        "fuel",
        "terminal",
        "customised",
        "redeem",
        "movie",
        "travel",
        "voucher",
        "delivery",
        "courier",
        "discounted",
        "waiver",
    }:
        return None
    if not keys or re.search(
        r"\b(?:except|instead|not|nahi|ignore|skip|without)\b|नहीं|छोड़कर",
        q,
        re.IGNORECASE,
    ):
        return None
    if (
        result := rates(q, lang)
        or exact_bundle(q, lang)
        or loan_fields(keys, lang)
        or tariff_fields(q, lang)
    ):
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
    if result := named_fields(q, lang):
        return result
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


@cache
def attributes():
    """Index literal attribute tokens for set intersections, including nonfinancial prose."""
    result = {}
    for row in table():
        for word in terms(row["attribute"]):
            result.setdefault(word, []).append(row)
    return result


def exact_bundle(q, lang):
    """Collect complete typed fields only. A missing slot sends the entire request to the writer."""
    keys = terms(q)
    if keys & {
        "change",
        "skip",
        "miss",
        "missed",
        "misses",
        "automatically",
        "close",
        "grace",
        "pause",
        "default",
        "consecutive",
        "failure",
        "nomination",
        "nominee",
        "tax",
        "penalty",
        "premature",
        "renewal",
        "closure",
        "insurance",
        "commission",
        "withdrawal",
        "transfer",
        "waiver",
        "taxation",
        "tds",
        "foreclosure",
        "special",
        "staff",
        "employee",
        "promotional",
        "benefit",
        "payout",
        "calculator",
        "eligibility",
        "discount",
        "reward",
        "payment",
        "late",
        "increase",
        "decrease",
        "replacement",
        "overdue",
        "dispute",
        "refund",
        "switch",
        "online",
        "offline",
        "joint",
        "ब्रांच",
        "बदल",
        "बदलने",
        "नामांकन",
        "टैक्स",
        "चाबी",
    }:
        return None
    products = keys & {"fd", "rd", "fcnr"}
    if products:
        if keys & {
            "loan",
            "depositing",
            "credit",
            "card",
            "locker",
            "upi",
            "maturity",
            "banking",
            "business",
            "green",
            "planet",
            "nre",
            "nro",
            "nri",
            "currency",
            "usd",
            "cad",
            "eur",
            "gbp",
            "tax",
            "convert",
            "investment",
            "sector",
            "balance",
            "return",
            "early",
            "break",
            "fee",
            "new",
            "corporate",
            "guarantee",
            "fixed",
            "कंपनी",
            "निवेश",
        }:
            return None
        if tenures(q) or "rate" in keys and "rd" not in products:
            return None
        if keys & {"overdraft", "borrow", "utilized", "od"}:
            products = {"overdraft"}
        requests = []
        if keys & {
            "minimum",
            "smallest",
            "starting",
            "start",
            "entry",
            "amount",
            "contribution",
        } or re.search("कम से कम|शुरू|न्यूनतम", q):
            requests.extend((k, "minimum") for k in sorted(products))
        if keys & {"tenure", "longest", "duration", "period", "term", "समय"}:
            requests.append(("fd", "tenure"))
        if (
            keys & {"interest", "earn", "extra", "additional", "अतिरिक्त"}
            and "overdraft" in products
        ):
            requests.append(("overdraft", "interest"))
        elif "rd" in products and keys & {
            "interest",
            "earn",
            "extra",
            "senior",
            "pensioner",
            "बुज़ुर्गों",
        }:
            if not (
                keys & {"senior", "extra", "pensioner", "बुज़ुर्गों"} or (age(q) or 0) >= 60
            ):
                return None
            if age(q) is not None and age(q) < senior_rule()[0]:
                return None
            requests.append(("rd", "interest"))
        elif keys & {"interest", "rate", "earn"}:
            return None
        if "fd" not in products and ("fd", "tenure") in requests:
            return None
        if (
            "minimum" in keys
            and "tenure" in keys
            and not keys & {"amount", "smallest", "deposit"}
        ):
            requests = [pair for pair in requests if pair[1] != "minimum"]
        if "समय" in keys and "amount" not in keys:
            requests = [pair for pair in requests if pair[1] != "minimum"]
    elif keys & {"personal", "loan"} == {"personal", "loan"}:
        if keys & {
            "interest",
            "date",
            "rate",
            "emi",
            "credit",
            "fee",
            "processing",
            "application",
            "apply",
            "online",
            "account",
            "salary",
            "purpose",
            "document",
            "foreclose",
            "age",
            "approval",
            "pre",
            "disbursal",
            "collateralized",
            "ब्याज",
            "आवेदन",
        }:
            return None
        requests = []
        if keys & {"maximum", "most", "upper", "ceiling"} and (
            keys & {"amount", "most", "limit"} or not "tenure" in keys
        ):
            requests.append(("personal", "amount"))
        if "tenure" in keys:
            requests.append(("personal", "tenure"))
        if keys & {"collateral", "pledge", "unsecured"}:
            requests.append(("personal", "collateral"))
    else:
        return None
    if not requests:
        return None
    lines = []
    sources = []
    for product, attr in requests:
        options = []
        for row in attributes().get(attr, []):
            p = approved_passages()[row["id"]]
            product_words = terms(row["variant"])
            if product not in product_words or (
                product_words
                & {"overdraft", "green", "planet", "shield", "special", "senior"}
            ) - {product}:
                continue
            if "|" in row["quote"] or row["date"]:
                continue
            if (
                attr == "interest"
                and product == "rd"
                and "senior" not in terms(row["quote"])
            ):
                continue
            if attr == "amount" and not re.search(
                r"up to|maximum", row["value"], re.IGNORECASE
            ):
                continue
            options.append(row)
        if not options:
            return None
        row = min(
            options,
            key=lambda r: (
                "year" in terms(r["value"]) if attr == "tenure" else False,
                len(r["quote"]),
            ),
        )
        p = approved_passages()[row["id"]]
        value = row["value"]
        if attr == "interest":
            if product == "rd":
                threshold, definition = senior_rule()
                sources.append(definition)
                line = {
                    "en": f"Senior citizens aged {threshold} or above get {value} additional interest on recurring deposits.",
                    "hi": f"{threshold} साल या उससे अधिक उम्र के वरिष्ठ नागरिकों को आरडी पर {value} अतिरिक्त ब्याज मिलता है।",
                    "hinglish": f"{threshold} saal ya usse zyada ke senior citizens ko RD par {value} extra interest milta hai.",
                }[lang]
            elif "only" in row["quote"].lower():
                line = {
                    "en": row["quote"],
                    "hi": "ओवरड्राफ्ट पर ब्याज सिर्फ इस्तेमाल की गई रकम पर लगता है।",
                    "hinglish": "Overdraft mein interest sirf use hui amount par lagta hai.",
                }[lang]
            else:
                return None
        elif attr == "collateral":
            if "no" not in row["quote"].lower().split():
                return None
            line = {
                "en": row["quote"],
                "hi": "पर्सनल लोन के लिए गिरवी रखने की ज़रूरत नहीं है।",
                "hinglish": "Personal loan unsecured hai, collateral nahi chahiye.",
            }[lang]
        else:
            name = {
                "rd": "RD",
                "fd": "FD",
                "overdraft": "FD overdraft",
                "personal": "Personal loan",
                "fcnr": "FCNR",
            }[product]
            label = {
                "tenure": "tenure",
                "minimum": "minimum monthly instalment"
                if product == "rd"
                else "minimum deposit",
                "amount": "amount",
            }[attr]
            hi = {
                "tenure": "अवधि",
                "minimum": "न्यूनतम मासिक किस्त" if product == "rd" else "न्यूनतम जमा",
                "amount": "राशि",
            }[attr]
            amount = value.replace("Rs ", "₹").replace("Rs. ", "₹")
            translated = (
                amount.replace("from ", "")
                .replace("up to ", "अधिकतम ")
                .replace("days", "दिन")
                .replace("months", "महीने")
                .replace("years", "साल")
                .replace(" to ", " से ")
                .replace("lakh", "लाख")
            )
            line = {
                "en": f"{name} {label}: {amount}.",
                "hi": f"{name} की {hi} {translated} है।",
                "hinglish": f"{name} ka {label} {amount} hai.",
            }[lang]
        lines.append(line)
        sources.append(p)
    return reply(lang, lines, sources)


def loan_fields(keys, lang):
    """Use table labels and exact row selectors, preserving units and exceptions."""
    if not keys & {"processing", "interest", "rate"} or not keys & {
        "loan",
        "tractor",
        "car",
        "wheeler",
        "mbl",
    }:
        return None
    if keys & {
        "date",
        "change",
        "discount",
        "staff",
        "employee",
        "waiver",
        "special",
        "emi",
        "age",
        "insurance",
        "subsidy",
        "overdue",
        "penalty",
        "default",
        "annual",
        "pre",
        "foreclosure",
        "reduction",
        "fee-free",
        "female",
        "women",
        "salary",
        "income",
        "collateralized",
        "delay",
        "extra",
        "बदल",
        "बदलने",
        "बकाया",
        "late",
        "repayment",
        "closure",
        "tax",
        "tenure",
        "gst",
    }:
        return None
    qualifiers = keys & {
        "new",
        "used",
        "personal",
        "gold",
        "education",
        "car",
        "wheeler",
        "tractor",
        "mbl",
        "collateral",
        "guarantee",
        "two",
        "three",
    }
    if (
        not qualifiers
        or qualifiers & {"tractor", "car", "wheeler"}
        and not qualifiers & {"new", "used"}
    ):
        return None
    candidates = []
    for p, row in indexes()[1]:
        if "processing" not in p["section"][-1].lower():
            continue
        name = terms(row["variant"])
        if (
            not name & qualifiers
            or name
            & {
                "new",
                "used",
                "personal",
                "gold",
                "education",
                "car",
                "wheeler",
                "tractor",
                "mbl",
                "collateral",
                "guarantee",
                "two",
                "three",
            }
            - qualifiers
        ):
            continue
        if not row["value"] or "%" not in row["value"]:
            continue
        if "processing" in terms(row["attribute"]) and "processing" not in keys:
            continue
        if "interest" in terms(row["attribute"]) and not keys & {"rate", "interest"}:
            continue
        candidates.append((p, row))
    if not candidates or not qualifiers <= set().union(
        *(terms(r["variant"]) for _, r in candidates)
    ):
        return None
    lines = []
    sources = []
    for p, r in candidates:
        name = r["variant"]
        attr = r["attribute"]
        value = r["value"].replace("Rs ", "₹").replace("Upto", "Up to")
        line = {
            "en": f"{name}, {attr}: {value}.",
            "hi": f"{name} पर {attr} {value.replace('Up to', 'अधिकतम ')} है।",
            "hinglish": f"{name} ke liye {attr} {value} hai.",
        }[lang]
        lines.append(line)
        sources.append(p)
    return reply(lang, lines, sources)


def named_fields(q, lang):
    """Resolve comparisons only when every named selector is present and unambiguous."""
    keys = terms(q)
    if keys & {
        "waived",
        "refund",
        "reward",
        "fuel",
        "transaction",
        "online",
        "point",
        "cashback",
        "withdrawal",
        "cash",
        "taxation",
        "interest",
        "dispute",
        "emi",
        "mortgage",
        "overdraft",
        "income",
    }:
        return None
    lines = []
    sources = []
    selected = keys & CARDS
    if "markup" in keys and selected and "debit" not in keys:
        for p, row in indexes()[1]:
            if "variant" not in row["conditions"] or "markup" not in terms(
                row["attribute"]
            ):
                continue
            if not selected & terms(row["variant"]):
                continue
            name = row["variant"]
            if "xcite" in terms(name) and "swipeup" not in keys:
                continue
            rate = row["value"]
            lines.append(
                {
                    "en": f"{name} foreign currency markup is {rate}.",
                    "hi": f"{name} का विदेशी मुद्रा मार्कअप {rate} है।",
                    "hinglish": f"{name} ka foreign currency markup {rate} hai.",
                }[lang]
            )
            sources.append(p)
        if len(lines) == len(selected):
            if len(lines) == 2:
                from decimal import Decimal

                values = [
                    Decimal(m[1])
                    if (m := re.search(r"(\d+(?:\.\d+)?)%", line))
                    else Decimal(0)
                    for line in lines
                ]
                if values[0] != values[1]:
                    low = 0 if values[0] < values[1] else 1
                    lines.append(
                        {
                            "en": (
                                "The first markup is lower.",
                                "The second markup is lower.",
                            ),
                            "hi": ("पहला मार्कअप कम है।", "दूसरा मार्कअप कम है।"),
                            "hinglish": (
                                "Pehla markup kam hai.",
                                "Doosra markup kam hai.",
                            ),
                        }[lang][low]
                    )
            return reply(lang, lines, sources)
        return None
    if "discount" in keys and "locker" in keys:
        names = keys & (SAVINGS | {"senior"})
        if not names or keys & {
            "royale",
            "world",
            "secretary",
            "chartered",
            "eligibility",
            "condition",
            "availability",
            "family",
            "branch",
        }:
            return None
        groups = {}
        for row in table():
            if not {"locker", "discount"} <= terms(row["variant"]):
                continue
            match = terms(row["attribute"]) & names
            if len(match) == 1 and (row["value"] == "No" or row["value"].endswith("%")):
                groups.setdefault(row["id"], {})[next(iter(match))] = row
        for key, group in groups.items():
            if group.keys() == names:
                for row in group.values():
                    name = row["attribute"]
                    value = row["value"]
                    lines.append(
                        {
                            "en": f"{name} locker discount: {value}.",
                            "hi": f"{name} में लॉकर की छूट {'नहीं है' if value == 'No' else value + ' है'}।",
                            "hinglish": f"{name} mein locker discount {'nahi' if value == 'No' else value} hai.",
                        }[lang]
                    )
                return reply(lang, lines, [approved_passages()[key]])
    if (
        keys & {"xpress", "smartloan"}
        and "loan" in keys
        and "processing" in keys
        and "closure" in keys
    ):
        for p, row in indexes()[1]:
            if (
                not keys & terms(row["variant"]) & {"smartloan", "xpress"}
                or "variant" not in row["conditions"]
            ):
                continue
            lines.append(f"{row['attribute']}: {row['value']}.")
            sources.append(p)
        if len(lines) == 2:
            return reply(lang, lines, sources)
    if (
        not selected
        or "debit" in keys
        or keys
        & {
            "markup",
            "tax",
            "gst",
            "limit",
            "instant",
            "cash",
            "annualized",
            "penalty",
            "minimum",
            "discount",
            "freebies",
            "rate",
            "offer",
        }
    ):
        return None
    if not keys & {"fee", "annual", "lifetime", "joining", "जुड़ते"}:
        return None
    for p, row in indexes()[1]:
        if (
            "annual" not in terms(row["attribute"])
            or not terms(row["variant"]) & selected
        ):
            continue
        name = row["variant"]
        value = row["value"]
        if not re.search(
            r"annual|monthly|one time|per annum|lifetime", value, re.IGNORECASE
        ):
            return None
        if "joining" in keys and "joining" not in value.lower():
            return None
        if "free" in keys and "free" not in value.lower():
            return None
        lines.append(
            {
                "en": f"{name}: {value}.",
                "hi": f"{name} की शर्त {value} है।",
                "hinglish": f"{name} ke liye {value} hai.",
            }[lang]
        )
        sources.append(p)
    if len(lines) == len(selected):
        return reply(lang, lines, sources)
    return None


def tariff_fields(q, lang):
    """Resolve named exceptions and default/exception comparisons from one complete row."""
    keys = terms(q)
    if (
        "debit" not in keys
        or "card" not in keys
        or not keys & {"replacement", "markup"}
    ):
        return None
    if keys & {
        "credit",
        "loan",
        "annual",
        "renewal",
        "reward",
        "waiver",
        "atm",
        "fee-free",
        "discount",
        "student",
        "monthly",
        "business",
        "lost",
        "delivery",
        "courier",
        "time",
    }:
        return None
    selected = keys & SAVINGS
    if not selected:
        return None
    focus = "replacement" if "replacement" in keys else "markup"
    matches = [
        (p, r)
        for p, r in indexes()[1]
        if "debit" in terms(r["product"])
        and focus in terms(r["value"])
        and selected <= terms(r["value"])
    ]
    if len(matches) != 1:
        return None
    p, r = matches[0]
    value = r["value"]
    fields = {}
    if focus == "replacement":
        for amount, variant in re.findall(
            r"(₹\s*[\d,]+) for (\w+) account", value, re.IGNORECASE
        ):
            fields[variant.lower()] = amount
    else:
        for variant, rate in re.findall(r"\b([\w]+) - (\d+(?:\.\d+)?%)", value):
            fields[variant.lower()] = rate
        for rate, names in re.findall(r"\(([\d.]+%) for ([^)]+)\)", value):
            for name in names.split(","):
                if terms(name) <= keys:
                    fields[name.strip().lower()] = rate
                    selected.add(name.strip().lower())
        if keys & {"chartered", "secretary"} and not any(
            " " in name for name in selected
        ):
            return None
    if not selected <= fields.keys():
        return None
    lines = []
    for name in sorted(selected):
        label = name.title()
        amount = fields[name]
        lines.append(
            {
                "en": f"{label} {focus}: {amount}.",
                "hi": f"{label} का {focus} {amount} है।",
                "hinglish": f"{label} ka {focus} {amount} hai.",
            }[lang]
        )
    if m := re.search(r"GST applicable at (\d+%)", value):
        lines.append(
            {
                "en": f"GST of {m[1]} applies to charges.",
                "hi": f"शुल्क पर {m[1]} GST लागू है।",
                "hinglish": f"Charges par {m[1]} GST alag hai.",
            }[lang]
        )
    return reply(lang, lines, [p])
