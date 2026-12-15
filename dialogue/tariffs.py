"""Compose public SIMULATED tariff answers exclusively from pinned rows."""

import re
from decimal import Decimal

from dialogue.answers import Reply, approved_passages, say
from dialogue.conditions import senior_rule
from dialogue.teams import team
from kb.facets import age
from kb.rate_slots import amount, callable_mode, category, digits, direction, duration
from kb.rate_table import key, normalize, publication, select
from kb.retrieve import canonical


class PublicHistory(list):
    """Only normalized public selection state. Never a bank result or keypad event."""

    last_lookup = None


def slots(raw, question, prior=None, comparison=False):
    case = normalize(raw, prior)
    q = canonical(question)
    # Re-bind unambiguous caller numbers locally. Model-supplied numeric
    # slots never get read back merely because a row covers that magnitude.
    spoken = digits(question)
    money_terms = re.findall(
        r"(?:₹|usd |eur |cad |gbp )?\s*\d+(?:\.\d+)?\s*(?:crore|lakh|thousand|hundred)(?:\s+(?:and |plus |\+ )?\d+(?: (?:thousand|hundred))?(?![\d.]| (?:month|year|day)))*",
        spoken,
    )
    marked = re.findall(
        r"(?:₹|usd |eur |cad |gbp )\s*\d+(?![\d.]| (?:crore|lakh|thousand|hundred))",
        spoken,
    )
    explicit = {amount(x) for x in money_terms + marked}
    if not comparison and len(explicit) == 1:
        case["amount"] = next(iter(explicit))
    if (
        "amount" in case
        and case["amount"] != (prior or {}).get("amount")
        and case["amount"] not in explicit
        and not re.search(r"(?<!\d)" + str(case["amount"]) + r"(?!\d)", spoken)
    ):
        raise ValueError("amount absent")
    if case.get("attribute") in {
        "cash withdrawal limit",
        "transaction limit",
        "cash deposit limit",
    }:
        if re.search(r"\b(?:daily|per day|each day|roz|har din)\b|रोज|प्रतिदिन|दैनिक", q):
            case["period"] = "daily"
        if "debit card" in q or "atm" in q:
            case["channel"] = "debit card"
    if not comparison:
        if case.get("family") == "loan":
            vehicle = set(q.split()) & {"new", "used"}
            if len(vehicle) == 1 and case["product"] in {
                "car",
                "two wheeler",
                "three wheeler",
                "tractor/ farm equipment",
            }:
                case["vehicle"] = vehicle.pop()
        if case["product"] in {"transfer", "cheque return"} and re.search(
            r"\b(?:inward|outward|incoming|outgoing|sending|send|receive)\b|आवक|जावक|भेज",
            q,
        ):
            case["direction"] = direction(q)
        if case["product"] in {"fd", "fcnr"}:
            spans = re.findall(
                r"\d+(?:\.\d+)? (?:year|month|day)(?: (?:and |aur |और |\+ )?\d+ day)?",
                spoken,
            )
            if (
                len(spans) == 1
                and "old" not in spoken
                and not re.search(r"\b(?:more|extra|add|longer)\b", q)
            ):
                case["tenure"] = duration(spans[0])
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
    if row["product"] == "fcnr" and case.get("currency"):
        facts["currency"] = case["currency"].upper()
    if "amount" in case and "amount" in facts:
        principal = case["amount"]
        units = f"{principal:,}"
        if principal and principal % 100000 == 0 and "currency" not in facts:
            units = f"{principal // 100000} lakh"
        facts["amount"] = f"{facts.get('currency', '₹')}{units} ({facts['amount']})"
    if "tenure" in case and "tenure" in facts:
        # Preserve calendar wording instead of presenting the comparison
        # key for a month-based tenure as a contractual day count.
        facts["tenure"] = (
            facts["tenure"].replace("Months", "months").replace("Day", "day")
        )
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
    if lang != "en":
        translations = {
            "regular": ("सामान्य", "regular"),
            "senior": ("वरिष्ठ नागरिक", "senior"),
            "months": ("महीने", "mahine"),
            "month": ("महीना", "mahina"),
            "day": ("दिन", "din"),
            "days": ("दिन", "din"),
            "to": ("से", "se"),
            "domestic": ("घरेलू", "domestic"),
            "year": ("साल", "saal"),
            "years": ("साल", "saal"),
        }
        for word, words in translations.items():
            desc = re.sub(
                r"\b" + word + r"\b",
                words[lang == "hinglish"],
                desc,
                flags=re.IGNORECASE,
            )
    if case["product"] == "fd" and "tenure" in case and "tenure" in facts:
        days = case["tenure"]
        # Exact year/day readback is independent of the comparison key used for residual months.
        if days % 365 in (0, 1):
            years, extra = divmod(days, 365)
            english = (
                f"{years} year"
                + ("s" if years != 1 else "")
                + (" and 1 day" if extra else "")
            )
            hindi = f"{years} साल" + (" और 1 दिन" if extra else "")
            mix = f"{years} saal" + (" aur 1 din" if extra else "")
            desc += ", " + {"en": english, "hi": hindi, "hinglish": mix}[lang]
    attr = row["attribute"]
    display = row["display_text"].rstrip(".")
    if lang == "hi":
        attr = {
            "rate": "ब्याज दर",
            "fee": "शुल्क",
            "annual fee": "वार्षिक शुल्क",
            "rent": "सालाना किराया",
            "minimum balance": "न्यूनतम बैलेंस",
            "minimum deposit": "न्यूनतम जमा",
            "processing fee": "प्रोसेसिंग शुल्क",
        }.get(attr, attr)
    if re.fullmatch(r"\(Annual Fee\) – [\d,]+", display, re.IGNORECASE):
        display = "₹" + display.split("– ")[1]
    if row["unit"] == "INR" and re.fullmatch(r"[\d,]+(?: AMB| AQB)?", display):
        display = "₹" + display
    if row["attribute"] == "rate" and row["family"] == "deposit":
        display += {"en": " per annum", "hi": " सालाना", "hinglish": " saalana"}[lang]
    if lang == "en":
        if re.match(
            "^(?:Loan amount|Senior citizens|Investment can|Flexible tenure|For (?:incremental )?balances)",
            display,
        ):
            return f"For {desc}, {display[0].lower() + display[1:]}."
        display = re.sub(r"^Annual Card Membership Fee - ", "", display)
        if display.startswith("Up to "):
            display = "up to " + display[6:]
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
    ceilings = [
        bool(re.search(r"up ?to", r["display_text"], re.IGNORECASE)) for r in rows
    ]
    if ceilings[0] != ceilings[1]:
        return ""
    if any(
        re.search(
            r"whichever|minimum|maximum|subject to|per month|\bor\b",
            r["display_text"],
            re.IGNORECASE,
        )
        for r in rows
    ):
        return ""
    diff = number(abs(Decimal(str(a["value"])) - Decimal(str(b["value"]))))
    price = (
        ("₹" + diff)
        if a["unit"] == "INR"
        else diff + (" percentage point" if diff == "1" else " percentage points")
    )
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
            statement = speak(row, case, lang)
            if statement not in lines:
                lines.append(statement)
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
    if len(selected) == 1 and len(requested) == 1:
        from dialogue.completeness import missing_side

        side = missing_side(question, lines[0], 1)
        if side:
            gap = unconfirmed(lang, team(question), question, side)
            lines.append(gap.text)
            queue = gap.queue
    if len(selected) == 2 and len(requested) == 2:
        difference = delta(selected, lang)
        if difference:
            lines.append(difference)
        elif re.search(
            r"how much (?:more|less)|difference|अंतर|farak", question, re.IGNORECASE
        ):
            gap = unconfirmed(lang, team(question), question, "difference")
            lines.append(gap.text)
            queue = gap.queue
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
