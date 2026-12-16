"""One call-local agenda and public frame. Only the public projection goes to the writer."""

import re
from functools import cache

from dialogue.conditions import CARDS, SAVINGS, senior_rule
from dialogue.quantities import caller_age, number_words
from kb.rate_slots import amount, callable_mode, digits, duration
from kb.rate_table import key, publication
from kb.retrieve import canonical

PRODUCT = re.compile(
    r"\b(fcnr|fd|rd|locker|cheque return|neft|imps|rtgs|debit card|credit card|"
    r"(?:personal|gold|car|home|education|business) loan|savings?|current account|mutual fund|insurance)\b"
)
VARIANTS = CARDS | SAVINGS | {"chartered accountant", "instant emi", "xpress emi"}
BOTH = re.compile(
    r"\b(?:both|compare|versus|vs|difference|either|dono|donon|all|each)\b|दोनों|तुलना|अंतर"
)
OTHER = re.compile(r"\b(?:other (?:one|card|product)|dusra|doosra)\b|दूसर[ेाी]")
MONEY = re.compile(
    r"(?:₹\s*|rs\.? |inr )?\d+(?:\.\d+)?\s*(?:crore|lakh|thousand|hundred)(?:\s+(?:and |aur |और )?\d+(?: (?:thousand|hundred))?(?![\d.]| (?:month|year|day|lakh|crore)))*"
    r"|(?:₹\s*|rs\.? |inr )\d+|\d+ (?:rupees?|rupaye|रुपये|रुपए)"
)
TERM = re.compile(
    r"(\d+(?:\.\d+)?) (year|month|day)(?: (?:and |aur |और |से |plus )?(\d+) day)?"
)
DIMENSIONS = {
    "residency": {"domestic", "nre", "nro"},
    "currency": {"usd", "eur", "gbp", "cad"},
    "customer_category": {"regular", "senior"},
    "direction": {"inward", "outward"},
    "vehicle": {"new", "used"},
    "size": {"small", "medium", "large", "file"},
    "location_category": {"urban", "core"},
    "channel": {"neft", "imps", "rtgs"},
}


@cache
def variants_in_table():
    return VARIANTS | {
        key(r["variant"])
        for r in publication()["rows"]
        if r["variant"] and len(key(r["variant"]).split()) > 1
    }


def ordered(names, q):
    return list(
        dict.fromkeys(
            m[0]
            for m in re.finditer(
                r"\b(?:"
                + "|".join(map(re.escape, sorted(names, key=len, reverse=True)))
                + r")\b",
                q,
            )
        )
    )


def family(product):
    if product in {"neft", "rtgs", "imps"}:
        return "transfer"
    if product.endswith(" loan"):
        return "loan"
    if product in {"saving", "savings"}:
        return "savings"
    return product


def update(previous, text):
    """Unmentioned dimensions survive a follow-up. A topic switch starts a clean frame."""
    # Corrections such as "not regular, senior" replace a dimension.
    # Do not treat a negated withdrawal right as a negated value.
    text = re.sub(
        r"\bnot (?:an? )?(?:regular|senior|non[ -]?callable|callable|inward|outward|domestic|nre|nro)\b(?=.*(?:senior|regular|callable|inward|outward|domestic|nre|nro))",
        "",
        text,
        flags=re.IGNORECASE,
    )
    q = canonical(number_words(text))
    q = re.sub(r"\b(?:incoming|receiv\w*)\b|आवक", "inward", q)
    q = re.sub(r"\b(?:outgoing|send\w*)\b|जावक|भेज", "outward", q)
    q = re.sub(r"\bpounds?\b|पाउंड", "gbp", q)
    q = re.sub(r"\beuros?\b|यूरो", "eur", q)
    q = re.sub(r"second[- ]hand", "used", q)
    for word, letter in zip(("ए", "बी", "सी", "डी"), "abcd", strict=True):
        q = q.replace(word + " category", letter + " category").replace(
            "category " + word, "category " + letter
        )
    products = list(dict.fromkeys(family(v) for v in PRODUCT.findall(q)))
    variants = ordered(variants_in_table(), q.replace("विद्यार्थी", "student"))
    # Longest-first matching already consumed nested words. Keep a
    # separately named base product alongside a qualified variant.
    if not re.search(r"\b(?:compare|and|aur|versus|vs|regular|both)\b|और|दोनों", q):
        variants = [
            v for v in variants if not any(v != w and v in w.split() for w in variants)
        ]
    if "debit card" not in products:
        variants = [v.removesuffix(" savings") for v in variants]
    if "debit card" in products and re.search(r"\bgold\b", q):
        variants.append("gold")
    if not products and set(variants) & (CARDS | {"chartered accountant"}):
        products = ["credit card"]
    if (
        not products
        and set(variants) & SAVINGS
        and previous.get("products") not in (["debit card"], ["credit card"])
    ):
        products = ["savings"]
    frame = dict(previous)
    if products:
        if set(products).isdisjoint(frame.get("products", [])) and not re.search(
            r"\bsame\b|वही", q
        ):
            frame.clear()
        frame["products"] = products
    if variants:
        old = frame.get("variants", [])
        if len(variants) == 1 and old and variants != old:
            frame["partners"] = list(dict.fromkeys([old[-1], *variants]))
        if len(variants) > 1:
            frame["partners"] = variants
        frame["variants"] = variants
        frame["recent_variants"] = list(
            dict.fromkeys([*frame.get("recent_variants", []), *variants])
        )[-8:]
    elif re.search(r"\bplus\b|प्लस", q) and frame.get("variants"):
        old = frame["variants"][-1]
        if old + "plus" in CARDS:
            frame.update(variants=[old + "plus"], partners=[old, old + "plus"])
    elif frame.get("partners"):
        if OTHER.search(q):
            frame["variants"] = [
                next(
                    (x for x in frame["partners"] if x != frame["variants"][-1]),
                    frame["variants"][0],
                )
            ]
        elif BOTH.search(q):
            frame["variants"] = frame["partners"]
    if frame.get("recent_variants") and re.search(
        r"\b(all|sabhi|teeno[n]?|chaaro[n]?)\b|सभी|तीनों|चारों", q
    ):
        frame["variants"] = frame["recent_variants"]
    for name, vocabulary in DIMENSIONS.items():
        if values := ordered(vocabulary, q):
            frame[name] = values
            if name == "customer_category":
                frame.pop("age", None)
    if not BOTH.search(q):
        for name in (
            "customer_category",
            "direction",
            "residency",
            "vehicle",
            "variants",
        ):
            if (
                len(frame.get(name, [])) > 1
                and frame[name] != previous.get(name)
                and re.search(
                    r"\b(?:actually|instead|i meant|not|nahi)\b|नहीं|की जगह", q
                )
            ):
                frame[name] = frame[name][-1:]
    if (age := caller_age(text)) is not None:
        frame.update(
            age=age,
            customer_category=["senior" if age >= senior_rule()[0] else "regular"],
        )
    if re.search("callable|premature withdrawal|early withdrawal|समय से पहले", q):
        frame["callable"] = [callable_mode(q)]
        if "non" in q and re.search(r"(?<!non )(?<!non-)\bcallable", q):
            frame["callable"] = [True, False]
    if (
        re.search(r"\b(?:reverse|flip|opposite|other way|ulta)\b|उलट|विपरीत", q)
        and not ordered(DIMENSIONS["direction"], q)
        and len(frame.get("direction", [])) == 1
    ):
        frame["direction"] = [
            "inward" if frame["direction"] == ["outward"] else "outward"
        ]
    if m := re.search(
        r"(?:category|class|श्रेणी) ([a-d])\b|\b([a-d]) (?:category|श्रेणी)", q
    ):
        frame["location_category"] = [m[1] or m[2]]
    if re.search(r"\b(?:first|year one|pehl\w*)\b|पहल", q):
        frame["occurrence"] = ["first"]
    if re.search(r"\b(?:later|second|next|renew\w*|year two|subsequent)\b|अगली", q):
        frame["occurrence"] = ["later"]
    spoken = digits(number_words(text))
    spoken = re.sub(
        r"(\d+) year (?:and |aur |और )?(\d+) month",
        lambda m: f"{12 * int(m[1]) + int(m[2])} month",
        spoken,
    )
    amounts = []
    for match in MONEY.finditer(spoken):
        # A suggested fee is not a new principal for the next calculation.
        if re.search(
            r"(?:fee|charge|penalty|minimum fee) (?:is |of )?$", spoken[: match.start()]
        ):
            continue
        try:
            amounts.append(amount(match[0].strip()))
        except ValueError:
            continue
    correction = re.search(
        r"\b(?:actually|i meant|instead|rather|sorry|nahi|correction)\b|नहीं|असल में|की जगह",
        q,
    )
    if amounts:
        frame["amount"] = amounts[-1:] if correction and not BOTH.search(q) else amounts
    spans = []
    for m in TERM.finditer(spoken.replace(" more day", " day")):
        if m[2] == "year" and float(m[1]) >= 16:
            continue
        try:
            d = duration(f"{m[1]} {m[2]}") + int(m[3] or 0)
        except ValueError:
            continue
        if m[2] == "day" and frame.get("tenure"):
            if re.search(r"add|more|extra|longer|बढ़|badha|plus", q):
                d += frame["tenure"][-1]
            elif re.search("remove|subtract|less|हटा|घटा", q):
                d = frame["tenure"][-1] - d
        spans.append(d)
    if spans:
        frame["tenure"] = spans[-1:] if correction and not BOTH.search(q) else spans
    return frame


class CallState(list):
    """List interface for the existing bounded public exchange history.
    The agenda is never serialized to a prompt or appended to the history.
    """

    last_lookup = None

    def __init__(self, history=()):
        super().__init__(history)
        self.frame = {}
        self.items = []
        self.held = []
        self.last_rows = ()
        self.prices = {}
        for caller, _ in history:
            self.apply(caller)

    def remember(self, ids):
        self.last_rows = tuple(dict.fromkeys(ids))
        rows = [r for r in publication()["rows"] if r["id"] in self.last_rows]
        if (
            len(rows) >= 2
            and len({(r["family"], r["attribute"], r["unit"]) for r in rows}) == 1
            and all(r["variant"] and r["unit"] in {"INR", "%"} for r in rows)
        ):
            self.prices = {key(r["variant"]): r["value"] for r in rows}

    def apply(self, caller):
        frame = update(self.frame, caller)
        if frame.get("products") != self.frame.get("products"):
            self.prices = {}
        # An intervening request for clarification does not erase the
        # comparison. Resolve a relative reference from confirmed values.
        if len(self.prices) > 1 and set(frame.get("variants", [])) == set(self.prices):
            low = re.search(
                r"cheaper|lower|less expensive|कम है|kam hai", caller, re.IGNORECASE
            )
            high = re.search(
                r"costlier|higher|more expensive|ज़्यादा है|zyada hai",
                caller,
                re.IGNORECASE,
            )
            if bool(low) != bool(high):
                price = (min if low else max)(self.prices.values())
                names = [name for name, v in self.prices.items() if v == price]
                if len(names) == 1 and not re.search(
                    r"which|compare|दोनों|किसका|किसकी|dono", caller, re.IGNORECASE
                ):
                    frame["variants"] = names
        self.frame = frame
        return self.frame
