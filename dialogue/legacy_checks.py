"""Frozen 07f diagnostics only. Never used to authorize speech."""

import re
from decimal import Decimal
from functools import cache

from dialogue.answers import approved_passages
from dialogue.binding import FREE, attributes
from dialogue.cache_checks import literal, normalize
from dialogue.conditions import senior_rule
from dialogue.grounding import Rejected
from dialogue.quantities import caller_age, number_words, supported
from dialogue.tariffs import slots
from kb.rate_table import key, matches, publication
from kb.retrieve import canonical


@cache
def source_rows():
    result = {}
    for row in publication()["rows"]:
        result.setdefault(row["source_passages"][0], []).append(row)
    return result


def requested_attribute(rows, text):
    tags = attributes(text)
    if re.search(r"minimum balance|\b[am]qb\b|\bamb\b|न्यूनतम बैलेंस", text):
        tags.add("minimum balance")
    if re.search(r"interest|\brate\b|ब्याज|दर", text) and not tags:
        tags.add("rate")
    return [r for r in rows if any(r["attribute"].startswith(t) for t in tags)]


def selection_text(text):
    return re.sub(r"\bpounds?\b|पाउंड|स्टर्लिंग", "gbp", canonical(text))


def comparison_rows(pool, scoped, case, question, spoken):
    """Bind only dimensions being compared. Never override a single caller selection."""
    from dialogue.conditions import CARDS

    asked, said = selection_text(question), selection_text(spoken)

    def named(value, text):
        return bool(value and re.search(r"\b" + re.escape(value) + r"\b", text))

    for dim in ("size", "currency", "direction", "customer_category"):
        choices = {r["conditions"].get(dim) for r in pool} - {None}
        targets = {v for v in choices if named(v, asked)}
        if len(targets) < 2:
            continue
        case.pop(dim, None)
        matches = {v for v in targets if named(v, said)}
        if not matches:
            matches = {r["conditions"].get(dim) for r in scoped} & targets
        if len(matches) == 1:
            case[dim] = matches.pop()
    variants = {r["variant"] for r in pool if r["variant"]}
    named_variants = {v for v in variants if named(key(v), asked)}
    if (
        len(named_variants) > 1
        or "compare" in asked
        or len(CARDS & set(asked.split())) > 1
    ):
        case.pop("variant", None)
        spoken_variants = {v for v in variants if named(key(v), said)}
        cited = {r["variant"] for r in scoped if r["variant"]}
        if len(cited) == 1:
            case["variant"] = cited.pop()
        elif len(spoken_variants) == 1:
            case["variant"] = spoken_variants.pop()
        elif CARDS & set(said.split()):
            others = {v for v in variants if v.lower().startswith("all other")}
            if len(others) == 1:
                case["variant"] = others.pop()


def condition_state(questions):
    """Latest explicit dimensions, shared with the whole-KB planner."""
    from dialogue.conditions import CARDS, SAVINGS
    from kb.rate_slots import callable_mode

    state = {}
    for question in questions:
        q = canonical(number_words(question))
        directions = set(q.split()) & {"inward", "outward"}
        if len(directions) == 1:
            state["direction"] = directions.pop()
        elif "direction" in state and re.search(
            r"\b(?:reverse|opposite|other way|ulta)\b|उलट|विपरीत", q
        ):
            state["direction"] = (
                "inward" if state["direction"] == "outward" else "outward"
            )
        products = set(q.split()) & (SAVINGS | CARDS)
        if products:
            state["products"] = sorted(products)
        elif "plus" in q.split() and state.get("products"):
            state["products"] = [
                v + "plus" if v + "plus" in CARDS else v for v in state["products"]
            ]
        categories = set(q.split()) & {"regular", "senior"}
        if categories:
            state["categories"] = sorted(categories)
        if (years := caller_age(q)) is not None:
            state["categories"] = ["senior" if years >= senior_rule()[0] else "regular"]
        if re.search(r"callable|premature withdrawal|early withdrawal|समय से पहले", q):
            if re.search(r"non[ -]*callable", q) and re.search(
                r"(?<!non )(?<!non-)\bcallable", q
            ):
                state.pop("callable", None)
            else:
                state["callable"] = callable_mode(q)
    return state


def conditions(rows, question, history, spoken):
    """Infer the lookup identity from the cited cell and conditions from public turns."""
    scoped = requested_attribute(rows, question) or rows
    scoped = requested_attribute(scoped, spoken) or scoped
    product = scoped[0]["product"]
    family = scoped[0]["family"]
    pool = [
        r
        for r in publication()["rows"]
        if r["product"] == product
        and r["family"] == family
        and r["attribute"] in {x["attribute"] for x in scoped}
    ]
    case = {}
    years = None
    for q in [*(q for q, _ in history), question]:
        if (n := caller_age(q)) is not None:
            years = n
        elif re.search(r"\bregular\b|सामान्य|नियमित", canonical(q)):
            years = None
        try:
            case = slots(
                {
                    "product": product,
                    "family": family,
                    "attribute": scoped[0]["attribute"],
                },
                number_words(q),
                case,
            )
        except ValueError:
            continue
        labels = {
            r["variant"]
            for r in pool
            if r["variant"]
            and re.search(r"\b" + re.escape(key(r["variant"])) + r"\b", canonical(q))
        }
        if not labels:
            labels = {
                r["variant"]
                for r in pool
                if len(key(r["variant"]).split()) > 1
                and key(r["variant"]).split()[-1] in canonical(q).split()
            }
        if labels:
            longest = max(labels, key=len)
            case["variant"] = (
                longest
                if all(
                    key(v) in key(longest) and canonical(q).count(key(v)) <= 1
                    for v in labels
                )
                else ""
            )
        if (
            re.search(r"\b(next|thereafter|subsequent|second)\b|अगली", canonical(q))
            and product == "cheque return"
        ):
            case["occurrence"] = "later"
        for name in ("location_category", "size", "currency", "channel", "occurrence"):
            choices = {
                str(r["conditions"][name]) for r in pool if name in r["conditions"]
            }
            hits = [
                v
                for v in choices
                if re.search(r"\b" + re.escape(v) + r"\b", canonical(q))
            ]
            if len(hits) == 1:
                case[name] = hits[0]
    comparison_rows(pool, scoped, case, question, spoken)
    state = condition_state([q for q, _ in history] + [question])
    if product in {"transfer", "cheque return"} and "direction" in state:
        case["direction"] = state["direction"]
    if "plus" in canonical(question).split() and case.get("variant"):
        plus = [
            r["variant"]
            for r in pool
            if key(r["variant"]) == key(case["variant"]) + "plus"
        ]
        if plus:
            case["variant"] = plus[0]
    if product == "fd" and "callable" in state:
        case["callable"] = state["callable"]
    senior = (
        family == "deposit"
        and any(r["attribute"] == "rate" for r in scoped)
        and years is not None
        and years >= senior_rule()[0]
    )
    if senior:
        case["customer_category"] = "senior"
    elif product == "fd" and {"senior", "regular"} <= set(canonical(question).split()):
        case.pop("customer_category", None)
        for category in ("senior", "regular"):
            if category in set(canonical(spoken).split()):
                case["customer_category"] = category
                break

    def eligible(r):
        return (not case.get("variant") or r["variant"] == case["variant"]) and matches(
            r, case
        )

    selected = [r for r in pool if eligible(r)]
    if senior and not selected:
        selected = [
            r for r in scoped if r["conditions"].get("customer_category") == "senior"
        ]
    return selected, senior


def check(claim, question, history, *, caller=None):
    row = approved_passages().get(claim["passage_id"])
    quote = literal(claim["quote"])
    spoken = claim["say"].strip()
    if not row or not quote or quote not in literal(row["text"]):
        return "quote", []
    words = normalize(spoken)
    try:
        values, missing = supported(
            spoken, quote, [q for q, _ in history] + [caller or question]
        )
    except Rejected:
        return "number", []
    prices = {(v, u) for v, u in values if u in ("money", "%")}
    if (
        not prices
        and re.search(FREE, words)
        and not re.search(r"free nahi|not free", words)
    ):
        prices.add((Decimal(0), "money"))
    rows = source_rows().get(row["id"], [])
    if (
        rows
        and not prices
        and re.search(r"fee|charge|limit|balance|शुल्क|सीमा|फीस", words)
    ):
        prices = {(v, "money") for v, u in values if not u}
    if rows and prices:
        allowed, senior = conditions(rows, question, history, words)
        if senior and (
            not allowed
            or re.search(
                r"\bregular (?:customer|rate|citizen|depositor)\b|सामान्य ग्राहक|नियमित ग्राहक",
                words,
            )
            and not re.search(r"senior|वरिष्ठ", words)
        ):
            return "senior", allowed
        if len(allowed) == 1:
            r = allowed[0]
            unit = "%" if r["unit"] == "%" else "money"
            amounts = {v for v, u in prices if u == unit}
            # A monthly cell cannot establish an annualised claim.
            if re.search(r"per month|monthly", quote, re.IGNORECASE) and re.search(
                r"annual|saalana|yearly|सालाना", words
            ):
                amounts = set()
            if len(amounts) == 1 and Decimal(str(r["value"])) not in amounts:
                return "senior" if senior else "table", allowed
            if senior and amounts and Decimal(str(r["value"])) not in amounts:
                return "senior", allowed
    if missing:
        return "number", []
    return "", []
