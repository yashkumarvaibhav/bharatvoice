"""Compose public SIMULATED tariff answers exclusively from pinned rows."""

import re
from decimal import Decimal

from dialogue.answers import Reply, approved_passages, say
from dialogue.conditions import senior_rule
from dialogue.teams import team
from kb.facets import age
from kb.rate_slots import callable_mode, category, digits
from kb.rate_table import key, normalize, publication, select
from kb.retrieve import canonical


class PublicHistory(list):
    """Only normalized public selection state. Never a bank result or keypad event."""

    last_lookup = None


def slots(raw, question, prior=None, comparison=False):
    case = normalize(raw, prior)
    q = canonical(question)
    if not comparison:
        # A caller correction overrides a stale category, mode or residency.
        if case["product"] == "fd":
            if age(question) is not None:
                case["customer_category"] = category(question)
            elif re.search(r"\b(senior|regular)\b", q):
                case["customer_category"] = category(q)
            if re.search(
                r"callable|premature withdrawal|early withdrawal|समय से पहले", q
            ):
                case["callable"] = callable_mode(q)
            regions = re.findall(r"\b(domestic|nre|nro)\b", q)
            if regions:
                case["residency"] = regions[-1]
        if (
            prior
            and prior.get("tenure")
            and re.search(r"\b(add|extra|longer|more|plus)\b|और दिन", q)
        ):
            increment = re.search(r"\b(\d+) (?:more )?day\b", digits(question))
            if increment:
                case["tenure"] = prior["tenure"] + int(increment[1])
    return case


def labels(row):
    c = row["conditions"]
    raw = row["condition_sources"]
    result = {}
    if row["variant"]:
        result["variant"] = row["variant"]
    for k, v in c.items():
        if k == "callable":
            result[k] = "callable" if v else "non-callable"
        elif k == "location_category":
            result[k] = f"category {v.upper()}" if row["family"] == "locker" else v
        elif k == "tenure_min_days" or k == "tenure_max_days":
            result["tenure"] = raw["tenure"]
        elif k in ("amount_min", "amount_max"):
            terms = [
                op + raw[name]
                for name, op in (
                    ("amount_min", "from "),
                    ("amount_above", "above "),
                    ("amount_max", "up to "),
                    ("amount_below", "below "),
                )
                if name in raw
            ]
            result["amount"] = " ".join(terms)
        elif k == "occurrence":
            result[k] = raw[k]
        elif k in {"currency", "channel"}:
            result[k] = v.upper()
        else:
            result[k] = raw[k] if k != "customer_category" else v
    if c.get("channel") == "imps" and "direction" not in c:
        result["direction"] = "outward"
    return result


def clarify(rows, lang):
    # Choose a single distinguishing dimension, never disclose candidate prices.
    choices = [labels(r) | {"attribute": r["attribute"]} for r in rows]
    for field in (
        "channel",
        "variant",
        "residency",
        "currency",
        "direction",
        "customer_category",
        "callable",
        "vehicle",
        "size",
        "location_category",
        "rate_type",
        "occurrence",
        "period",
        "tenure",
        "amount",
        "attribute",
    ):
        values = list(dict.fromkeys(c[field] for c in choices if field in c))
        if len(values) < 2:
            continue
        names = ", ".join(values[:-1])
        last = values[-1]
        return say(
            lang,
            "clarify",
            f"Which applies, {names} or {last}?",
            f"कौन सा लागू है, {names} या {last}?",
            f"Kaunsa hai, {names} ya {last}?",
        )
    return None


def number(value):
    return format(Decimal(str(value)).normalize(), "f")


def speak(row, case, lang):
    facts = labels(row)
    if "amount" in case and "amount" in facts:
        facts["amount"] = (
            f"{facts.get('currency', '₹')}{case['amount']} ({facts['amount']})"
        )
    if "tenure" in case and "tenure" in facts:
        days = case["tenure"]
        facts["tenure"] = f"{days} days ({facts['tenure']})"
    if facts.get("variant", "").lower() in {
        "other",
        "other card variants",
        "all other au retail cards",
    }:
        facts["variant"] = case.get("variant", facts["variant"])
    product = row["product"]
    if product in {"fd", "rd", "fcnr", "lap"}:
        product = product.upper()
    if row["family"] == "loan":
        product += " loan"
    desc = ", ".join([product, *facts.values()])
    attr = row["attribute"]
    display = row["display_text"].rstrip(".")
    if row["unit"] == "INR" and re.fullmatch(r"[\d,]+(?: AMB| AQB)?", display):
        display = "₹" + display
    if attr == "rate" and row["family"] == "deposit":
        display += {"en": " per annum", "hi": " सालाना", "hinglish": " saalana"}[lang]
    text = {
        "en": f"For {desc}, the {attr} is {display}.",
        "hi": f"{desc} के लिए {attr} {display} है।",
        "hinglish": f"{desc} ke liye {attr} {display} hai.",
    }[lang]
    return text


def delta(rows, lang):
    a, b = rows
    if (
        a["unit"] != b["unit"]
        or a["unit"] not in ("INR", "%")
        or a["attribute"] != b["attribute"]
    ):
        return ""
    if any(
        re.search(
            r"whichever|minimum|maximum|subject to|per month|up to|upto|\bor\b",
            r["display_text"],
            re.IGNORECASE,
        )
        for r in rows
    ):
        return ""
    diff = number(abs(Decimal(str(a["value"])) - Decimal(str(b["value"]))))
    price = ("₹" + diff) if a["unit"] == "INR" else diff + " percentage points"
    return {
        "en": f"The difference is {price}.",
        "hi": f"अंतर {price} है।",
        "hinglish": f"Farak {price} hai.",
    }[lang]


def resolve(part, question, lang, previous, diagnostic):
    from dialogue.generation import unconfirmed

    attempts = diagnostic.setdefault("table_lookup", [])
    requested = part.get("slots", [])
    if isinstance(requested, dict):
        requested = [requested]
    if not isinstance(requested, list) or not 1 <= len(requested) <= 8:
        requested = [{}]
    lines = []
    sources = {}
    selected = []
    prompt = queue = None
    last = None
    for i, raw in enumerate(requested):
        result = {"outcome": "cannot_confirm"}
        attempts.append(result)
        try:
            case = slots(raw, question, previous, len(requested) > 1)
            options = select(case)
            if case.get("product"):
                last = case
            if any(
                r["id"] in group
                for group in publication()["conflicts"]
                for r in options
            ):
                options = []
        except (ValueError, TypeError, KeyError, ArithmeticError, OSError):
            options = []
        if len(options) == 1:
            row = options[0]
            selected.append(row)
            lines.append(speak(row, case, lang))
            ids = row["source_passages"]
            sources.update({k: approved_passages()[k] for k in ids})
            if "age" in (raw.get("conditions") or {}) or age(question) is not None:
                rule = senior_rule()[1]
                sources[rule["id"]] = rule
            result.update(outcome="one_row", row=row["id"])
        elif options and (question_prompt := clarify(options, lang)):
            result["outcome"] = "clarify"
            prompt = prompt or question_prompt
        else:
            side = ""
            if len(requested) > 1:
                side = (
                    {
                        "en": ["the first case", "the second case"],
                        "hi": ["पहले विकल्प", "दूसरे विकल्प"],
                        "hinglish": ["pehla option", "doosra option"],
                    }[lang][i]
                    if i < 2
                    else "other"
                )
            if (
                isinstance(raw, dict)
                and isinstance(raw.get("variant"), str)
                and raw["variant"]
            ):
                side = next(
                    (
                        r["variant"]
                        for r in publication()["rows"]
                        if key(r["variant"]) == key(raw["variant"])
                        and key(r["variant"]) in canonical(question)
                    ),
                    side,
                )
            gap = unconfirmed(lang, team(question), question, side)
            lines.append(gap.text)
            queue = gap.queue
    if len(selected) == 2 and len(requested) == 2:
        difference = delta(selected, lang)
        if difference:
            lines.append(difference)
    for date in dict.fromkeys(
        r["effective_date"] for r in selected if r["effective_date"]
    ):
        lines.append(
            {
                "en": f"Effective {date}.",
                "hi": f"{date} से लागू।",
                "hinglish": f"{date} se lagu.",
            }[lang]
        )
    if prompt:
        lines.append(prompt.text)
    return Reply(
        lang,
        "clarify" if prompt or not selected else "answer",
        " ".join(lines),
        queue,
        tuple(sources.values()),
    ), last
