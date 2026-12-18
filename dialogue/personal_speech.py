"""Speech for verified SIMULATED projections only."""

import calendar
import re
from datetime import date
from decimal import Decimal

HINDI_MONTHS = (
    "",
    *[
        "जनवरी",
        "फरवरी",
        "मार्च",
        "अप्रैल",
        "मई",
        "जून",
        "जुलाई",
        "अगस्त",
        "सितंबर",
        "अक्टूबर",
        "नवंबर",
        "दिसंबर",
    ],
)


def number(value):
    value = Decimal(str(value))
    if not value.is_finite() or value < 0:
        raise ValueError
    raw = format(value, "f").removesuffix(".00")
    whole, dot, fraction = raw.partition(".")
    groups = [whole[-3:]]
    head = whole[:-3]
    while head:
        groups.append(head[-2:])
        head = head[:-2]
    return ",".join(reversed(groups)) + dot + fraction


def day(value, lang):
    d = date.fromisoformat(str(value))
    names = HINDI_MONTHS if lang == "hi" else calendar.month_name
    return f"{d.day} {names[d.month]} {d.year}"


def choose(lang, en, hi, mix):
    return {"en": en, "hi": hi, "hinglish": mix}[lang]


def listing(items, lang):
    if not items:
        raise ValueError
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + choose(lang, " and ", " और ", " aur ") + items[-1]


def holdings(fields, lang):
    def masked(label):
        if not isinstance(label, str) or not re.fullmatch("[0-9]{4}", label):
            raise ValueError
        return label

    products = []
    accounts = {}
    for label, name in fields["savings"]:
        if not re.fullmatch("[A-Za-z &-]{2,48}", name):
            raise ValueError
        accounts.setdefault(name, []).append(masked(label))
    for name, labels in accounts.items():
        n = len(labels)
        count = choose(
            lang, ("a", "two", "three"), ("एक", "दो", "तीन"), ("ek", "do", "teen")
        )[n - 1]
        ends = listing(labels, lang)
        suffix = "s" if n > 1 else ""
        products.append(
            choose(
                lang,
                f"{count} {name} savings account{suffix} ending {ends}",
                f"{ends} वाले {count} {name} बचत खाते"
                if n > 1
                else f"{ends} वाला एक {name} बचत खाता",
                f"{ends} wale {count} {name} savings account{suffix}"
                if n > 1
                else f"{ends} wala ek {name} savings account",
            )
        )
    if fields["fd"]:
        products.append(choose(lang, "a fixed deposit", "एक एफडी", "ek FD"))
    if fields["loan"]:
        products.append(choose(lang, "a loan", "एक लोन", "ek loan"))
    for kind, labels in (
        ("debit", fields["debit"]),
        ("credit", [fields["credit"]] if fields["credit"] else []),
    ):
        for v in labels:
            label = masked(v)
            hindi = "डेबिट" if kind == "debit" else "क्रेडिट"
            products.append(
                choose(
                    lang,
                    f"a {kind} card ending {label}",
                    f"{label} वाला {hindi} कार्ड",
                    f"{label} wala {kind} card",
                )
            )
    text = listing(products, lang)
    return choose(
        lang, f"You have {text}.", f"आपके पास {text} हैं।", f"Aapke paas {text} hain."
    )


def totals(fields, lang):
    total = number(fields["recorded_deposits"])
    lines = [
        choose(
            lang,
            f"Your savings and fixed deposit together come to ₹{total}.",
            f"आपके बचत खातों और एफडी में कुल ₹{total} हैं।",
            f"Aapki savings aur FD mila kar ₹{total} hain.",
        )
    ]
    if fields.get("loan_balance") is not None:
        loan = number(fields["loan_balance"])
        lines.append(
            choose(
                lang,
                f"You owe ₹{loan} on your loan.",
                f"आपके लोन पर ₹{loan} बाकी हैं।",
                f"Aapke loan par ₹{loan} baaki hain.",
            )
        )
    if fields.get("cc_outstanding") is not None:
        card = number(fields["cc_outstanding"])
        lines.append(
            choose(
                lang,
                f"Your credit card outstanding balance is ₹{card}.",
                f"आपके क्रेडिट कार्ड पर ₹{card} बाकी हैं।",
                f"Aapke credit card par ₹{card} baaki hain.",
            )
        )
    return " ".join(lines)


def schedule(lang, key, value):
    when = day(value, lang)
    return {
        "fd_maturity": (
            f"Your fixed deposit matures on {when}.",
            f"आपकी एफडी {when} को पूरी होगी।",
            f"Aapki FD {when} ko mature hogi.",
        ),
        "cc_due": (
            f"The due date on your credit card statement is {when}.",
            f"आपके क्रेडिट कार्ड के बिल में भुगतान की तारीख {when} है।",
            f"Aapke credit card bill ki due date {when} hai.",
        ),
        "emi_due": (
            f"Your EMI is scheduled for {when}.",
            f"आपकी किस्त की तारीख {when} है।",
            f"Aapki EMI ki date {when} hai.",
        ),
        "cc_bill": (
            f"Your credit card bill date is {when}.",
            f"आपके क्रेडिट कार्ड के बिल की तारीख {when} है।",
            f"Aapke credit card ki bill date {when} hai.",
        ),
    }[key][{"en": 0, "hi": 1, "hinglish": 2}[lang]]
