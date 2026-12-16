"""Execute validated public queries against the entire pinned SIMULATED tariff."""

from dataclasses import dataclass
from decimal import Decimal

from dialogue.answers import Reply, approved, approved_passages
from dialogue.conditions import senior_rule
from dialogue.queries import UNKNOWN, Invalid, Term, domains, rows
from dialogue.row_speech import choose, period, sentence
from dialogue.tariffs import number
from kb.rate_table import matches


@dataclass(frozen=True)
class Result:
    reply: Reply
    rows: tuple = ()
    conclusion: str = ""
    field: str = ""


def clarify(lang, key, member=None):
    choices = {
        "callable": "callable / non-callable",
        "amount": choose(lang, "amount", "राशि", "rakam"),
        "tenure": choose(
            lang,
            "term in days, months or years",
            "अवधि दिन, महीने या साल में",
            "tenure din, mahine ya saal mein",
        ),
        "quantity": choose(lang, "how many", "कितने", "kitne"),
        "reference": choose(
            lang,
            "which option and conditions",
            "कौन सा विकल्प और शर्तें",
            "kaunsa option aur shartein",
        ),
        "fact": "rate / fee / rent",
    }
    for family in ("deposit", "transfer", "locker"):
        for k, values in domains(family).items():
            choices.setdefault(k, " / ".join(str(v).upper() for v in sorted(values)))
    if member and member.get("residency") == "fcnr":
        choices["currency"] = " / ".join(
            sorted(v.upper() for v in domains("deposit")["currency"] if v != "inr")
        )
    label = choices.get(key, choices["reference"])
    text = choose(
        lang,
        f"Please confirm {label}?",
        f"कृपया बताइए, {label}?",
        f"Please batayenge, {label}?",
    )
    return Result(Reply(lang, "clarify", text), field=key)


def need(m, *keys):
    for k in keys:
        if m.get(k, "missing") in UNKNOWN:
            raise Invalid(k)


def lookup(family, fact, m):
    """Return a unique applicable row or a proved exclusion and its sources."""
    c = {
        k: v
        for k, v in m.items()
        if v not in UNKNOWN and k not in ("quantity", "attribute", "age")
    }
    attr = {"locker": "rent", "transfer": "fee", "deposit": "rate"}[family]
    product = family
    proof = []
    required = []
    if family == "deposit":
        need(m, "residency")
        fcnr = c["residency"] == "fcnr"
        product = "fcnr" if fcnr else "fd"
        if fact in ("minimum", "tenure"):
            attr = "minimum deposit" if fact == "minimum" else "tenure"
            if fact == "tenure" and c["residency"] != "domestic":
                raise Invalid("fact")
            c = {}
        else:
            if fcnr:
                required.append("currency")
                if {"age", "customer_category", "callable"} & m.keys() and any(
                    m.get(k, "missing") != "missing"
                    for k in ("age", "customer_category", "callable")
                ):
                    raise Invalid("reference")
                del c["residency"]
            else:
                if m.get("currency") == "uncertain":
                    raise Invalid("currency")
                c.pop("currency", None)
                if type(m.get("age")) == int:
                    threshold, source = senior_rule()
                    c["customer_category"] = (
                        "senior" if m["age"] >= threshold else "regular"
                    )
                    proof.append(source["id"])
                elif m.get("age") == "uncertain":
                    raise Invalid("customer_category")
                required.extend(["customer_category", "callable"])
            required.extend(["tenure", "amount"])
            if "tenure" in c:
                c["tenure"] = m["tenure"].key()
            minimum = next(
                r
                for r in rows(family)
                if r["product"] == product and r["attribute"] == "minimum deposit"
            )
            if "amount" in c and c["amount"] < minimum["value"]:
                return None, minimum["source_passages"]
    elif family == "locker":
        need(m, "size", "location_category")
        if m.get("attribute") in UNKNOWN:
            raise Invalid("attribute")
    else:
        need(m, "channel", "direction")
        if c["direction"] == "outward" and any(
            r["conditions"].get("channel") == c["channel"]
            and ("amount_min" in r["conditions"] or "amount_max" in r["conditions"])
            for r in rows(family)
        ):
            need(m, "amount")
    pool = [
        r for r in rows(family) if r["product"] == product and r["attribute"] == attr
    ]
    selected = [r for r in pool if matches(r, c)]
    if not selected:
        # A negative answer is about this publication, never service eligibility.
        scope = [
            r
            for r in pool
            if all(
                r["conditions"].get(k) == c[k]
                for k in ("residency", "currency")
                if k in c
            )
        ]
        return None, list(
            dict.fromkeys(pid for r in scope for pid in r["source_passages"])
        )
    need(c, *required)
    if len(selected) != 1:
        raise Invalid()
    return selected[0], proof + selected[0]["source_passages"]


def readback(m, lang, full=False):
    parts = []
    if full:
        for k in (
            "residency",
            "customer_category",
            "channel",
            "direction",
            "size",
            "location_category",
        ):
            if (v := m.get(k)) and v not in UNKNOWN:
                parts.append(v.upper())
        if m.get("currency") not in (*UNKNOWN, None, "inr") and "amount" not in m:
            parts.append(m["currency"].upper())
        if type(m.get("callable")) == bool:
            parts.append("callable" if m["callable"] else "non-callable")
    if type(m.get("age")) == int:
        parts.append(choose(lang, "age ", "उम्र ", "umar ") + str(m["age"]))
    if type(m.get("amount")) == int:
        unit = m.get("currency", "missing")
        if m.get("residency") == "fcnr" and unit in UNKNOWN:
            parts.append(
                f"{m['amount']:,} "
                + choose(lang, "currency units", "मुद्रा इकाइयाँ", "currency units")
            )
        else:
            parts.append(
                ("₹" if unit == "inr" or unit in UNKNOWN else unit.upper() + " ")
                + f"{m['amount']:,}"
            )
    if isinstance(t := m.get("tenure"), Term):
        text = " ".join(
            f"{n} {unit}" + ("s" if abs(n) != 1 else "")
            for n, unit in [(t.months, "month"), (t.days, "day")]
            if n
        )
        parts.append(period(text, lang))
    return ", ".join(parts)


def calculate(fact, amounts, lang, rates):
    if fact == "total":
        total = "₹" + number(sum(amounts))
        return choose(
            lang, f"The total is {total}.", f"कुल शुल्क {total} है।", f"Total {total} hai."
        )
    if len(amounts) < 2:
        return ""
    out = []
    if fact in ("cheapest", "highest"):
        best = (min if fact == "cheapest" else max)(amounts)
        winners = ", ".join(str(i) for i, n in enumerate(amounts, 1) if n == best)
        low = fact == "cheapest"
        out.append(
            choose(
                lang,
                f"The {'lowest charge' if low else 'highest rate'} is for option {winners}.",
                f"विकल्प {winners} में सबसे {'कम शुल्क' if low else 'अधिक दर'} है।",
                f"Option {winners} mein sabse {'kam charge' if low else 'zyada rate'} hai.",
            )
        )
    if len(amounts) == 2 or fact == "difference":
        delta = max(amounts) - min(amounts)
        label = (
            number(delta) + " percentage point" + ("s" if delta != 1 else "")
            if rates
            else "₹" + number(delta)
        )
        title = "highest and lowest " if len(amounts) > 2 else ""
        out.append(
            choose(
                lang,
                f"The {title}difference is {label}.",
                f"अंतर {label} है।",
                f"Farak {label} hai.",
            )
        )
    return " ".join(out)


def execute(entry, lang):
    if not approved():
        raise ValueError("unapproved publication")
    q = entry.query
    lines = []
    citations = {}
    operands = []
    amounts = []
    for i, m in enumerate(entry.members, 1):
        try:
            if m.get("quantity") in UNKNOWN or (
                q.fact == "total" and len(entry.members) == 1 and "quantity" not in m
            ):
                raise Invalid("quantity")
            row, proof = lookup(q.family, q.fact, m)
        except Invalid as e:
            return clarify(lang, e.key, m)
        citations.update((pid, approved_passages()[pid]) for pid in proof)
        label = (
            choose(lang, f"Option {i}, ", f"विकल्प {i}, ", f"Option {i}, ")
            if len(entry.members) > 1
            else ""
        )
        details = readback(m, lang, row is None)
        if details and q.fact not in ("minimum", "tenure"):
            label += details + " — "
        if row is None:
            lines.append(
                label
                + choose(
                    lang,
                    "The published table has no matching offer.",
                    "प्रकाशित तालिका में यह विकल्प नहीं है।",
                    "Published table mein yeh option nahi hai.",
                )
            )
            continue
        operands.append(row["id"])
        text = sentence(row, lang)
        if row["unit"] in ("INR", "%") and q.fact != "minimum":
            count = m.get("quantity", 1)
            price = Decimal(str(row["value"])) * count
            amounts.append(price)
            if count > 1 and (len(entry.members) > 1 or q.fact != "total"):
                text += " " + choose(
                    lang,
                    f"For {count}, the total is ₹{number(price)}.",
                    f"{count} का कुल ₹{number(price)} है।",
                    f"{count} ka total ₹{number(price)} hai.",
                )
            elif count > 1:
                label += choose(
                    lang, f"For {count}, ", f"{count} के लिए, ", f"{count} ke liye, "
                )
        lines.append(label + text)
    extra = ""
    if len(amounts) == len(entry.members):
        extra = calculate(q.fact, amounts, lang, q.family == "deposit")
        if extra:
            lines.append(extra)
    return Result(
        Reply(lang, "answer", " ".join(lines), citations=tuple(citations.values())),
        tuple(operands),
        extra,
    )


def run(book, raw, caller, lang):
    try:
        entry = book.resolve(raw, caller)
    except Invalid as e:
        return clarify(lang, e.key)
    except ValueError:
        return clarify(lang, "reference")
    result = execute(entry, lang)
    book.save(entry)
    return result
