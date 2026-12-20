"""Execute validated public queries against the entire pinned SIMULATED tariff."""

from dataclasses import dataclass
from decimal import Decimal

from dialogue.answers import Reply, approved, approved_passages
from dialogue.material import lookup
from dialogue.queries import UNKNOWN, Invalid, Term
from dialogue.query_questions import question
from dialogue.row_speech import choose, period, sentence
from dialogue.tariffs import number


@dataclass(frozen=True)
class Result:
    reply: Reply
    rows: tuple = ()
    conclusion: str = ""
    field: str = ""
    schedule: bool = False


def clarify(lang, key, family=None, candidates=(), book=None):
    text = question(lang, key, family, candidates, book)
    return Result(Reply(lang, "clarify", text), field=key)


def alternative(lang, base, other):
    if not other:
        return ""
    delta = Decimal(str(other["value"])) - Decimal(str(base["value"]))
    if delta <= 0:
        return ""
    if other["conditions"].get("customer_category") == "senior":
        label = choose(
            lang, "The senior rate", "वरिष्ठ नागरिकों की दर", "Senior citizen rate"
        )
    else:
        label = choose(
            lang, "The non-callable rate", "नॉन-कॉलेबल दर", "Non-callable rate"
        )
    return choose(
        lang,
        f" {label} is {delta:.2f} percentage points higher.",
        f" {label} {delta:.2f} प्रतिशत अंक अधिक है।",
        f" {label} {delta:.2f} percentage points zyada hai.",
    )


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
        if type(m.get("quantity")) is int:
            parts.append(choose(lang, "count ", "संख्या ", "count ") + str(m["quantity"]))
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
        if rates and len(amounts) == 2:
            change = (
                choose(lang, "The rate changes by", "दर में बदलाव है", "Rate ka farak hai")
                if delta
                else choose(
                    lang, "The rate is unchanged.", "दर समान है।", "Rate same hai."
                )
            )
            return " ".join([*out, change + " " + label + "."])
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
    if q.family == "savings":
        from dialogue.incremental import savings

        return savings(entry, lang)
    lines = []
    citations = {}
    operands = []
    amounts = []
    for i, m in enumerate(entry.members, 1):
        if not entry.first:
            m = entry.effective(i - 1)
        try:
            match = lookup(q.family, q.fact, m, first=entry.first)
        except Invalid as e:
            return clarify(lang, e.key, q.family)
        if match.question:
            return clarify(lang, match.question, q.family, match.applicable)
        citations.update((pid, approved_passages()[pid]) for pid in match.sources)
        row = match.applicable[0] if match.applicable else None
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
            if (
                q.family == "deposit"
                and m.get("callable") is False
                and isinstance(m.get("amount"), int)
                and m["amount"] < 10_001_000
                and any(i in citations for i in ("rates-2-0-2", "rates-2-0-20"))
            ):
                lines.append(
                    choose(
                        lang,
                        "The non-callable minimum is ₹1,00,01,000.",
                        "नॉन-कॉलेबल के लिए न्यूनतम ₹1,00,01,000 है।",
                        "Non-callable minimum ₹1,00,01,000 hai.",
                    )
                )
            continue
        # A common price across several slabs still has just one multiplier.
        operands.extend(r["id"] for r in match.applicable)
        text = " ".join(sentence(r, lang) for r in match.applicable)
        text += alternative(lang, row, match.alternative)
        if row["unit"] in ("INR", "%") and q.fact != "minimum":
            count = m["quantity"] if type(m.get("quantity")) == int else 1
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


def present(entry, result, lang):
    """A unit-fee question may have a short schedule instead of one price."""
    q = entry.query
    if (
        q.family == "transfer"
        and q.fact == "fee"
        and 2 <= len(entry.members) <= 3
        and len(result.rows) == len(entry.members)
        and all(
            entry.effective(i).get("direction") == "inward"
            and "quantity" not in entry.effective(i)
            for i in range(len(entry.members))
        )
    ):
        from dialogue import bound, options

        group = [bound.index()[0][rid] for rid in result.rows]
        if len(set(result.rows)) == len(group):
            return Result(
                Reply(
                    lang,
                    "answer",
                    options.sentence(group, lang),
                    citations=result.reply.citations,
                ),
                result.rows,
                schedule=True,
            )
    if (
        q.family != "transfer"
        or q.fact != "fee"
        or len(entry.members) != 1
        or result.field not in ("direction", "channel", "amount")
    ):
        return result
    member = entry.effective(0)
    if result.field in member or member.get("quantity", 1) != 1:
        return result
    match = lookup(q.family, q.fact, member)
    group = match.applicable
    from dialogue.material import dimension
    from dialogue.options import sentence as schedule

    tiered = (
        result.field == "direction"
        and len(group) == 3
        and len({r["conditions"]["channel"] for r in group}) == 1
    )
    # Incoming may be flat with two explicitly labelled outgoing slabs.
    if not tiered and (
        not 2 <= len(group) <= 3
        or len({dimension(r, result.field) for r in group}) != len(group)
    ):
        return result
    if not tiered and any(
        k not in member
        and k != result.field
        and len({dimension(r, k) for r in group}) > 1
        for k in ("direction", "channel", "amount")
    ):
        return result
    return Result(
        Reply(
            lang,
            "answer",
            schedule(group, lang),
            citations=tuple(approved_passages()[pid] for pid in match.sources),
        ),
        tuple(r["id"] for r in group),
        schedule=True,
    )


def run(book, raw, caller, lang, *, wire=False):
    family = raw.get("family") if isinstance(raw, dict) else None
    try:
        entry = book.resolve(raw, caller, wire=wire)
    except Invalid as e:
        return clarify(lang, e.key, family, book=book)
    except ValueError:
        return clarify(lang, "reference", family, book=book)
    result = execute(entry, lang)
    book.save(entry)
    return present(entry, result, lang) if wire else result
