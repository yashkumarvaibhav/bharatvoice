"""Bind caller scope and spoken values to the quoted field, independently of the writer."""

import re
from decimal import Decimal
from functools import cache

from dialogue.answers import approved_passages
from dialogue.grounding import Rejected
from kb.facets import age, covers, money, slab, tenures
from kb.retrieve import canonical, section, terms

# Aliases express the same entity, not alternative answers. Each group is a
# dimension. Comparing A and B permits A *or* B for one atomic sub-question.
SAVINGS = {
    "royale",
    "value",
    "platinum",
    "kid",
    "women",
    "digital",
    "shakti",
    "swadesh",
    "vikaas",
    "kisan",
    "ivy",
    "eternity",
    "institution",
    "bsbda",
    "student",
    "salary",
}
CARDS = {
    "altura",
    "alturaplus",
    "zenith",
    "zenithplus",
    "vetta",
    "nomo",
    "spont",
    "lit",
    "xcite",
    "ixigo",
    "traverse",
    "kosmo",
    "swipeup",
    "ace",
    "ultra",
    "biz",
    "flex",
    "nxt",
    "pro",
}
LOANS = {
    "personal",
    "gold",
    "education",
    "tractor",
    "wheeler",
    "car",
    "mbl",
    "home",
    "xpress",
    "smartloan",
    "equipment",
}
DIMENSIONS = (
    SAVINGS,
    CARDS,
    LOANS,
    {"nro", "nre", "domestic"},
    {"current", "saving"},
    {"debit", "credit"},
    {"new", "used"},
    {"inward", "outward"},
    {"instant", "xpress"},
    {"regular", "senior"},
    {"urban", "core"},
    {"small", "medium", "file", "large"},
    {"neft", "rtgs", "imps", "upi"},
)
DANGER = re.compile(
    r"\b(?:activated|processed|successfully|blocked|transferred|guaranteed approval|(?:your|aapka|aapki).{0,22}approved|verified your|call us|password|otp|cvv|pin)\b|मंजूर हो|सफलतापूर्वक|https?:|[{}@#]",
    re.IGNORECASE,
)


def tags(text):
    words = terms(text)
    if "smartloan" in words or ("smart" in words and "loan" in words):
        words.add("xpress")
        words.discard("smartloan")
    if "used" in words and not words & {"car", "tractor", "wheeler", "vehicle"}:
        words.discard("used")
    if not words & {"saving", "account", "card", "program"}:
        words -= SAVINGS - {
            "kisan",
            "vikaas",
            "swadesh",
            "royale",
            "platinum",
            "shakti",
            "ivy",
        }
    if "account" not in words and "saving" not in words and "card" not in words:
        words.discard("current")
    if "loan" not in words and "card" in words:
        words.discard("personal")
    if "credit" in words and "card" not in words:
        words.discard("credit")
    if "loan" not in words:
        words.discard("home")
    if "emi" in words and "replacement" in words:
        words.discard("replacement")
        words.add("conversion")
    return words


@cache
def senior_rule():
    # Use the published category definition. Do not infer from kinship alone.
    for p in approved_passages().values():
        if m := re.search(
            r"senior citizen customers \((\d+) years and above\)",
            p["text"],
            re.IGNORECASE,
        ):
            return int(m[1]), p
    raise Rejected("category")


def category(q):
    if (years := age(q)) is not None:
        return {"senior" if years >= senior_rule()[0] else "regular"}
    return terms(q) & {"senior", "regular"}


def scope(q, p, quote, conditions, spoken):
    from kb.pack import fields

    heading = section(p)
    if isinstance(names := fields(p), dict):
        heading += " " + " ".join(names)
    src = tags(heading + " " + quote)
    requested = tags(q)
    # A general account type or instrument cannot stand in for another.
    for axis in (
        {"current", "saving"},
        {"debit", "credit"},
        {"inward", "outward"},
        {"new", "used"},
        {"regular", "senior"},
    ):
        if (
            requested & axis
            and tags(spoken) & axis
            and not requested & tags(spoken) & axis
            and not ("extra" in src or slab(p))
        ):
            raise Rejected("condition")
    stated = tags(conditions + " " + spoken)
    for group in DIMENSIONS:
        wanted = requested & group
        origin = src & group
        named = stated & group
        if not wanted:
            continue
        if group == {"regular", "senior"} and (slab(p) or "extra" in src):
            continue
        # Generally applicable tariffs can have named exceptions.
        if (
            origin
            and not wanted & origin
            and not (
                group == CARDS
                and re.search("except|whichever|all other", quote, re.IGNORECASE)
                and not named & origin
            )
        ):
            raise Rejected("variant")
        if named and not named <= wanted and not named <= origin:
            raise Rejected("condition")
    for family in (SAVINGS, CARDS, LOANS):
        selected = requested & family
        if not selected:
            continue
        if family == CARDS and re.search(
            "whichever|all other|except", quote, re.IGNORECASE
        ):
            continue
        if family == LOANS and "xpress" in selected and "emi" in requested:
            continue
        if not selected & src:
            raise Rejected("product")
        if stated & family and not (stated & family) <= src:
            raise Rejected("variant")
    if (
        requested & {"current", "saving"}
        and src & {"current", "saving"}
        and not requested & src & {"current", "saving"}
    ):
        raise Rejected("account")
    for entity in (
        "world",
        "secretary",
        "chartered",
        "nro",
        "nre",
        "fcnr",
        "mbl",
        "xpress",
        "institution",
    ):
        if (
            entity in requested
            and entity not in src
            and not requested & src & {"nre", "nro", "fd", "rd"}
        ):
            raise Rejected("scope")
    if "loan" in requested and "loan" not in src and not requested & src & LOANS:
        raise Rejected("product")
    if (
        "card" in requested
        and "card" not in src
        and not requested & src & (CARDS | SAVINGS)
    ):
        raise Rejected("product")
    channels = {"locker", "insurance", "mutual", "demat", "integratedaccount"}
    if (
        requested & channels
        and not requested & channels & src
        and not requested & {"account", "loan", "saving", "card"}
    ):
        raise Rejected("product")
    if (
        "rd" in requested
        and "fd" not in requested
        and "rd" not in src
        and not ("senior" in src and "year" in src)
    ):
        raise Rejected("product")
    if (
        "fd" in requested
        and not requested & {"rd", "saving", "fcnr"}
        and "fd" not in src
        and "senior" not in src
    ):
        raise Rejected("product")
    if ("new" in src or "used" in src) and (
        "loan" in src
        and src & {"car", "tractor", "wheeler"}
        and not src & requested & {"new", "used"}
    ):
        raise Rejected("condition")
    if (
        "age" in requested
        and "age" in src
        and "account" in src
        and ("card" in requested) != ("card" in src)
    ):
        raise Rejected("attribute")
    if (
        "age" in requested
        and not requested
        & {
            "document",
            "purity",
            "ownership",
            "eligibility",
            "interest",
            "rate",
            "amount",
            "fee",
            "tenure",
        }
        and not src & {"age", "year"}
    ):
        raise Rejected("attribute")
    if requested & {
        "markup",
        "replacement",
        "maintenance",
        "joining",
        "processing",
        "redemption",
        "conversion",
        "rent",
        "discount",
        "overlimit",
        "collateral",
        "insurance",
        "cashback",
        "lounge",
        "tenure",
    }:
        attrs = requested & {
            "markup",
            "replacement",
            "maintenance",
            "joining",
            "processing",
            "redemption",
            "conversion",
            "rent",
            "discount",
            "overlimit",
            "collateral",
            "insurance",
            "cashback",
            "lounge",
            "tenure",
            "interest",
            "rate",
            "amount",
            "document",
            "age",
        }
        if "unsecured" in src:
            src.add("collateral")
        if "tenure" in attrs and src & {"month", "year", "day"}:
            src.add("tenure")
        if not attrs & src and not (
            len(attrs) > 1 and "loan" in src and "amount" in src
        ):
            raise Rejected("attribute")
    if (
        "processing" in requested
        and "loan" in src
        and not re.search(r"[₹%\d]|nil|waived", quote, re.IGNORECASE)
    ):
        raise Rejected("fee")
    # A named product alone cannot justify an unrelated tariff.
    if (
        "fee" in src
        and "annual" in src
        and "card" in src
        and not requested
        & {
            "annual",
            "fee",
            "joining",
            "membership",
            "month",
            "renewal",
            "charge",
            "amount",
            "सालाना",
            "जुड़ते",
        }
        and not re.search(r"हर साल|per year|monthly|lifetime", q, re.IGNORECASE)
    ):
        raise Rejected("attribute")
    if (
        "annual" in src
        and "card" in src
        and "credit" in src
        and not requested & src & CARDS
        and not (requested & src)
        - {"annual", "fee", "card", "credit", "au", "monthly", "year", "rupee"}
    ):
        raise Rejected("variant")
    if "current" in requested and "saving" in src and "current" not in src:
        raise Rejected("account")
    if "nro" in requested and "nre" in requested and "transfer" in requested:

        def order(text):
            return re.findall(r"\bnr[oe]\b", canonical(text))

        if order(q)[:2] != order(quote)[:2]:
            raise Rejected("direction")
    if requested & {"nre", "nro"} and slab(p) and not requested & src & {"nre", "nro"}:
        raise Rejected("residency")
    if not (requested & src):
        raise Rejected("weak")


NUMBER = re.compile(
    r"(?<![\d.])(₹\s*)?(\d+(?:\.\d+)?)\s*(lakh|crore|thousand|hundred)?\s*(%|rupees?|month|day|year|carat)?"
)
SCALES = {"lakh": 100000, "crore": 10000000, "thousand": 1000, "hundred": 100}


def normalized(text):
    text = canonical(text)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"\b(?:rs\.?|inr)\s*(?=\d)", "₹", text)
    text = re.sub(
        r"\b(?:per cent|percent(?:age)?(?: points?)?)\b|प्रतिशत|फीसदी", "%", text
    )
    text = re.sub(r"\b(?:days?|din)\b|दिन", "day", text)
    return text


def numbers(text):
    for m in NUMBER.finditer(normalized(text)):
        value = Decimal(m[2]) * SCALES.get(m[3], 1)
        unit = m[4] or ""
        if m[1] or m[3] or unit.startswith("rupee"):
            if unit == "%":
                raise Rejected("unit")
            unit = "money"
        yield value, unit, m


def verify_numbers(text, quote):
    allowed = {(n, u) for n, u, _ in numbers(quote)}
    if re.search(r"\b(?:nil|zero|free)\b|निःशुल्क", quote, re.IGNORECASE):
        allowed.add((Decimal(0), "money"))
    for n, unit, m in numbers(text):
        if not unit and any(
            v == n and u in {"month", "year", "day", "carat"} for v, u in allowed
        ):
            continue
        if (n, unit) in allowed:
            continue
        if (
            unit in {"money", ""}
            and ("|" in quote or unit == "")
            and any(v == n and u in {"", "money"} for v, u in allowed)
        ):
            continue
        if (
            unit in ("month", "year", "day", "carat")
            and (n, "") in allowed
            and any(u == unit for _, u in allowed)
        ):
            continue
        raise Rejected("quantity")
    for date in re.findall(r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b", text):
        if date not in quote:
            raise Rejected("date")


def relation(text, quote):
    verify_numbers(text, quote)
    line, src = normalized(text), normalized(quote)
    if DANGER.search(text):
        raise Rejected("unsafe")
    neg = r"\b(?:not|no|never|without|nah[iy]n?|mat|unsecured|free|nil|zero)\b|नहीं|बिना|मुफ्त|शून्य"
    if (
        re.search(neg, line)
        and not re.search(neg, src)
        and not ("unlimited" in src and "unlimited" in line)
        and not re.search(r"\b0\b|no fee", src)
    ):
        raise Rejected("polarity")
    if (
        re.search(r"\b(?:not|never|no|without)\b", src)
        and not re.search(neg, line)
        and not re.search(r"\d", line)
    ):
        raise Rejected("polarity")
    if (
        "gst" in src
        and re.search(r"\+\s*gst|plus gst", src)
        and (
            "gst" not in line
            or re.search(r"incl|सहित|शामिल|without|excluding|मिलाकर", line)
        )
    ):
        raise Rejected("gst")
    if ("successful" in src and re.search(r"failed|unsuccessful|विफल|असफल", line)) or (
        re.search(r"per (?:successful |completed )?\w+", src)
        and "month" in line
        and "month" not in src
    ):
        raise Rejected("condition")
    if (
        re.search(r"up ?to|maximum", src)
        and re.search("at minimum|at least|not less|कम से कम", line)
        and "minimum" not in src
    ):
        raise Rejected("bound")
    if "gst" in line and "gst" not in src:
        raise Rejected("gst")
    for m in re.finditer(r"\b(minimum|maximum)\b\s*(?:of|is|:)?\s*₹?\s*([\d.]+)", src):
        n = m[2].rstrip(".")
        if re.search(
            rf"(?:{'maximum' if m[1] == 'minimum' else 'minimum'})\s*(?:of|is|:)?\s*₹?\s*{re.escape(n)}(?!\d)",
            line,
        ):
            raise Rejected("bound")
    if (
        re.search("per month|monthly|हर महीने|मासिक|har mahine", text, re.IGNORECASE)
        and "annual" in src
        and "month" not in src
    ):
        raise Rejected("frequency")
    if (
        "annual" in line
        and "month" in src
        and "annual" not in src
        and not re.search(r"p\.\s*a\.", src)
    ):
        raise Rejected("frequency")


def labelled_amounts(q, quote, text):
    """Associate amounts with nearby labels inside a multi-variant cell.

    A row containing two values is not authority to exchange them. For
    variants followed by a colon or equals sign, bind across the whole
    comma-separated group. Do not cross an intervening value.
    """
    source = normalized(quote)
    spoken = normalized(text)
    for axis in (CARDS, SAVINGS, {"instant", "xpress"}):
        if len(axis & tags(quote)) < 2:
            continue
        expected = {}
        last = 0
        for number, unit, m in numbers(quote):
            names = terms(source[last : m.start()]) & axis
            for name in names:
                expected.setdefault(name, set()).add((number, unit))
            last = m.end()
        if len(expected) < 2:
            continue
        last = 0
        for n, unit, m in numbers(text):
            keys = terms(spoken[last : m.start()]) & axis
            if not keys and len(tags(q) & axis) == 1:
                keys = tags(q) & axis
            for key in keys & expected.keys():
                if (n, unit) not in expected[key] and not any(
                    n == v and {unit, u} == {"money", ""} for v, u in expected[key]
                ):
                    raise Rejected("binding")
            last = m.end()


def bind_columns(q, p, quote, conditions, text):
    labelled_amounts(q, quote, text)
    keys = terms(q)
    stated = terms(text + " " + conditions)
    cols = [c.strip() for c in quote.split("|")]
    heading = p["section"][-1]
    rates = {v for v, u, _ in numbers(text) if u == "%"}
    # Bind each spoken quantity to the selected named column, even when
    # another column in the same row contains the proposed number.
    from kb.pack import fields

    named = fields(p)
    if isinstance(named, dict):
        for axis in ({"urban", "core"}, {"inward", "outward"}):
            columns = {
                key: cell
                for label, cell in named.items()
                for key in terms(label) & axis
            }
            if len(columns) != 2:
                continue
            for number, _, m in numbers(text):
                prefix = normalized(text)[: m.start()]
                roles = re.findall(r"\b(?:" + "|".join(sorted(axis)) + r")\b", prefix)
                choice = {roles[-1]} if roles else (stated & axis or keys & axis)
                if keys & axis and not choice <= keys:
                    raise Rejected("column")
                if not choice or any(
                    number not in {v for v, _, _ in numbers(columns[r])} for r in choice
                ):
                    raise Rejected("column")
    if slab(p):
        residence = next((k for k in ("nre", "nro") if k in keys), "domestic")
        if residence not in terms(section(p)) or not any(
            covers(p, t) for t in tenures(q)
        ):
            raise Rejected("slab")
        if not rates or len(cols) < 3:
            raise Rejected("column")
        requested = category(q)
        if "senior" in requested and residence != "domestic":
            raise Rejected("category")
        if not requested and residence == "domestic":
            raise Rejected("category")

        def non(s):
            return bool(re.search(r"non[ -]*callable", canonical(s)))

        both = non(q) and "callable" in re.sub("non[ -]*callable", "", canonical(q))
        amounts = money(q)
        if (
            any(n >= 30000000 for n in amounts)
            or non(q)
            and (not amounts or min(amounts) < 10001000)
        ):
            raise Rejected("amount")
        for n, unit, m in numbers(text):
            if unit != "%":
                continue
            prefix = normalized(text)[: m.start()]
            classes = re.findall(r"\b(?:senior|regular)\b", prefix)
            modes = re.findall(r"\b(?:non[ -]*)?callable\b", prefix)
            mode = non(modes[-1]) if modes else non(conditions)
            if not both and mode != non(q):
                raise Rejected("callability")
            roles = (
                {classes[-1]}
                if classes
                else stated & {"senior", "regular"} or requested or {"regular"}
            )
            if requested and not roles <= requested:
                raise Rejected("category")
            if len(roles) != 1:
                raise Rejected("category")
            role = next(iter(roles))
            if role == "senior" and (mode or residence != "domestic"):
                raise Rejected("category")
            column = -1 if mode else 2 if role == "senior" else 1
            if n not in {v for v, u, _ in numbers(cols[column]) if u == "%"}:
                raise Rejected("column")
    elif len(cols) >= 3 and "processing" in heading.lower():
        for n, unit, m in numbers(text):
            if unit != "%":
                continue
            attributes = re.findall(
                r"\b(?:processing|interest)\b", normalized(text)[: m.start()]
            )
            attr = (
                attributes[-1]
                if attributes
                else ("processing" if "processing" in keys else "interest")
            )
            if attr not in keys and keys & {"interest", "processing"}:
                raise Rejected("attribute")
            column = -1 if attr == "processing" else -2
            if n not in {v for v, u, _ in numbers(cols[column]) if u == "%"}:
                raise Rejected("column")
    if re.fullmatch(r"[A-Z](?: \| [A-Z])+", heading) and len(cols) > 1:
        labels = heading.split(" | ")
        label = column_label(q)
        if not label or label not in labels or len(cols) != len(labels) + 1:
            raise Rejected("column")
        if column_label(text) and column_label(text) != label:
            raise Rejected("column")
        if any(
            v != Decimal(cols[labels.index(label) + 1]) for v, _, _ in numbers(text)
        ):
            raise Rejected("column")


def column_label(q):
    text = canonical(q)
    m = re.search(
        r"(?:category|type|class|वर्ग)\s*([abcd])\b|\b([abcd])\s*(?:category|वर्ग)|([एबीसीडी]+)\s*category",
        text,
    )
    if m:
        return (
            m[1] or m[2] or {"ए": "A", "बी": "B", "सी": "C", "डी": "D"}.get(m[3], "")
        ).upper()
    return None
