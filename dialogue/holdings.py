"""Typed personal read intents and bounded formatting of Control projections."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from app.contracts import Entities
from dialogue.answers import say
from dialogue.questions import ACTION, PRIVATE, URGENT
from dialogue.refusals import forbidden
from dialogue.rewrite import product_terms
from dialogue.session import Request
from kb.retrieve import terms


def intent(q, context="", slot=None):
    """This function proposes reads only, never a card action."""
    if (
        not q
        or product_terms(q)
        and not (
            context == "fd"
            and re.search(r"\b(?:on it|its|uska|uski|us par)\b|उस पर|उसका|उसकी|उसमें", q)
            and re.search(r"rate|interest|ब्याज|दर|byaj", q)
            and not re.search(
                r"would|if |open|agar|khol|अगर|खोल|यदि|नया|senior|वरिष्ठ", q
            )
        )
        or forbidden(q)
        or ACTION.search(q)
        or URGENT.search(q)
        or re.search(
            r"\d{4}|ending|ends in|last four digits of the account|आखिरी \d", q
        )
    ):
        return None
    keys = terms(q)
    own = PRIVATE.search(q)
    follow = re.search(
        r"\b(it|that|same|this|those|its|us par|uska|uski|usi|woh|that one|last|latest|check)\b|उसमें|उस पर|उसका|इससे|वो|देख|उसकी|उस खाते",
        q,
    )
    if context == "debit" and re.search(r"atm|pos|shops?|एटीएम|दुकान", q):
        follow = True
    if not own and not (follow and context):
        return None
    if re.search(
        r"\b(if i|could i open|general rule|annual fee|minimum balance|average balance|processing|what if|eligible to open)\b|न्यूनतम|खोलना",
        q,
    ):
        return None
    if "lounge" in keys:
        return None
    if (
        "fd" in keys
        or context == "fd"
        and follow
        and not keys & {"saving", "loan", "card", "emi"}
    ):
        if re.search("nominee|नामांक|payout|proceeds|आएंगे|आएँगे|मिलेंगे", q):
            return Request(intent="fd_payout")
        if re.search(r"matur|expire|परिपक्व|पूरी|तारीख|कब|kab", q):
            return Request(intent="fd_maturity")
        if keys & {"balance", "amount", "total", "रुपये", "पैसे", "paisa"}:
            return Request(intent="fd_summary")
        if keys & {"interest", "rate"} or re.search("दर|ब्याज", q):
            return Request(intent="fd_rate")
    if (
        ("card" in keys or context == "credit")
        and re.search(
            r"\b(?:due (?:date|on|kab)|payment deadline|when.{0,30}(?:due|pay))\b|देय तारीख|भुगतान की तारीख|कब.{0,15}भुगतान",
            q,
        )
        and not re.search(r"debit|डेबिट|penalty|charges?|fees?|शुल्क|जुर्माना", q)
    ):
        return Request(intent="due_first")
    if keys & {"credit", "card"} and ("credit" in keys or context == "credit"):
        if re.search(r"\bowe\b", q):
            return Request(intent="cc_payment")
        if keys & {"limit"}:
            return Request(intent="cc_available")
        if re.search(r"bill|statement|बिल|स्टेटमेंट", q) and re.search(
            "date|when|तारीख|कब", q
        ):
            return Request(intent="statement")
        if re.search(r"owe|outstanding|balance|बकाया|dues?|बाकी", q) and not re.search(
            "when|date|कब|तारीख", q
        ):
            return Request(intent="cc_payment")
    if "emi" in keys or "instalment" in keys:
        if re.search("paid|debited|bounce|कटा|कटी|कब तक|failed", q):
            return None
        if keys & {"remaining", "left", "count"}:
            return Request(intent="emi_counts")
        return Request(intent="emi_due")
    if "loan" in keys and re.search(r"outstanding|balance|left|बकाया|बाकी", q):
        return Request(intent="loan_outstanding")
    if (
        "debit" in keys
        and "card" in keys
        or context == "debit"
        and not keys & {"saving", "loan", "fd", "transaction", "account"}
    ):
        if re.search(r"last (?:four|4)|आखिरी चार|अंतिम चार|status|blocked", q):
            return Request(intent="debit_status")
        if re.search(
            r"atm|pos|ecom|shop|online|swipe|एटीएम|दुकान|ऑनलाइन|मशीन", q
        ) and not re.search(
            r"limit|fee|charge|lost|disable|international|abroad|transaction", q
        ):
            return Request(intent="switches")
    if (
        keys & {"saving", "account", "balance", "transaction"}
        or context == "saving"
        and follow
    ):
        if re.search(r"main|primary|मुख्य|पहला|पहले खाते|pehla", q):
            slot = 1
        elif re.search(r"secondary|second|दूसर|dusra", q):
            slot = 2
        if re.search(
            r"above|below|over |last week|पिछले|से अधिक|more than|yesterday|कल |both|दोनों|ledger|hold|separately",
            q,
        ):
            return None
        selected = Entities(slot=slot)
        if re.search(r"opened|opening date|खोलने की|खोला", q):
            return Request(intent="account_opened", entities=selected)
        if re.search(r"type|kind|variant|किस तरह|प्रकार", q):
            return Request(intent="account_type", entities=selected)
        if re.search(
            r"latest|last |recent|transaction|लेनदेन|debit tha|credit tha", q
        ) and not keys & {"loan", "emi", "fd", "card", "salary"}:
            return Request(
                intent="last_debit"
                if "debit" in keys and "credit" not in keys
                else "transactions",
                entities=selected,
            )
        if "balance" in keys or re.search(r"पैसे|कितने|पैसा", q):
            return Request(intent="balance", entities=selected)
    return None


def formatted(lang, request, decision):
    fields = decision.fields
    kind = request.intent

    def read(en, hi, mix):
        return say(lang, "read", en, hi, mix)

    def number(key):
        v = Decimal(str(fields.get(key)))
        if not v.is_finite() or v < 0:
            raise ValueError
        return format(v, "f").removesuffix(".00")

    try:
        if kind in {
            "fd_summary",
            "fd_rate",
            "loan_outstanding",
            "cc_available",
            "cc_payment",
        }:
            key, label, unit = {
                "fd_summary": ("fd_balance", "FD balance", "₹"),
                "fd_rate": ("fd_rate_pct", "FD interest rate", "%"),
                "loan_outstanding": ("loan_balance", "Loan outstanding", "₹"),
                "cc_available": ("cc_limit", "Credit card limit", "₹"),
                "cc_payment": ("cc_outstanding", "Credit card outstanding", "₹"),
            }[kind]
            value = number(key)
            amount = unit + value if unit == "₹" else value + unit
            return read(
                f"Your recorded {label} is {amount}.",
                f"आपका दर्ज {label} {amount} है।",
                f"Aapka recorded {label} {amount} hai.",
            )
        if kind == "emi_due" and "emi_amount" in fields:
            amount = number("emi_amount")
            when = date.fromisoformat(str(fields["emi_due"]))
            return read(
                f"Your EMI is ₹{amount}, due on {when}.",
                f"आपकी ईएमआई ₹{amount} है, तारीख {when} है।",
                f"Aapki EMI ₹{amount} hai, due date {when} hai.",
            )
        if kind == "emi_counts":
            paid, left = number("emis_paid"), number("emis_left")
            return read(
                f"{paid} EMIs paid, {left} remaining.",
                f"{paid} किस्तें दी गई हैं, {left} बाकी हैं।",
                f"{paid} EMIs paid hain, {left} baaki hain.",
            )
        if kind == "statement":
            when = date.fromisoformat(str(fields["cc_bill"]))
            return read(
                f"Your recorded credit card bill date is {when}.",
                f"क्रेडिट कार्ड बिल की दर्ज तारीख {when} है।",
                f"Credit card ki bill date {when} hai.",
            )
        if kind == "account_type" and re.fullmatch(
            "[A-Za-z &-]{2,48}", fields["account_type"]
        ):
            name = fields["account_type"]
            return read(
                f"Your savings account type is {name}.",
                f"आपका बचत खाता {name} है।",
                f"Aapka savings account {name} hai.",
            )
        if kind in ("switches", "pos_status", "debit_status") and re.fullmatch(
            "[0-9]{4}", fields["last4"]
        ):
            label = fields["last4"]
            if kind == "debit_status" and fields["block_state"] in {
                "TEMPORARY",
                "PERMANENT",
                "UNBLOCKED",
            }:
                state = fields["block_state"]
                return read(
                    f"Debit card ending {label}, block status {state}.",
                    f"डेबिट कार्ड के आखिरी चार अंक {label} हैं, ब्लॉक स्थिति {state}।",
                    f"Debit card ke last four {label} hain, block status {state}.",
                )
            flags = [
                f"{channel.upper()} {'enabled' if fields[channel] else 'disabled'}"
                for channel in ("pos", "atm", "ecom")
                if type(fields.get(channel)) is bool
            ]
            if flags:
                text = ", ".join(flags)
                return read(
                    f"Debit card ending {label}: {text}.",
                    f"डेबिट कार्ड {label} पर {text}।",
                    f"Debit card {label} par {text}.",
                )
        if kind in {"last_debit", "transactions"}:
            if "no_matching_records" in decision.gaps:
                return read(
                    "No match in available records.",
                    "उपलब्ध रिकॉर्ड में मिलान नहीं है।",
                    "Available records mein match nahi hai.",
                )
            row = fields["transactions"][0]
            when = date.fromisoformat(str(row["txn_date"]))
            desc = row["description"]
            amount = Decimal(str(row["amount"]))
            direction = row["txn_type"]
            if (
                direction in {"Debit", "Credit"}
                and re.fullmatch(r"[A-Za-z /&-]{2,50}", desc)
                and amount.is_finite()
                and amount >= 0
            ):
                text = f"{when}, {direction}, {desc}, ₹{amount}"
                return read(
                    f"Latest in available records: {text}.",
                    f"उपलब्ध रिकॉर्ड में आखिरी लेनदेन {text}।",
                    f"Available records mein last transaction {text}.",
                )
    except (ValueError, TypeError, KeyError, InvalidOperation, IndexError):
        return None
    return None


def field_requested(q, field):
    """Require field evidence independently of a planner's read label."""
    patterns = {
        "fd_summary": r"principal|amount|balance|deposit|राशि|पैस|जमा|कितन|kitn",
        "fd_maturity": r"matur|expire|date|when|तारीख|कब|पूरी|परिपक्व|kab",
        "fd_rate": r"rate|interest|दर|ब्याज|byaj",
        "fd_payout": r"payout|proceeds|भुगतान",
        "emi_due": r"emi|instalment|किस्त|ईएमआई",
        "emi_counts": r"remaining|count|left|बाकी|बची",
        "loan_outstanding": r"owe|left|outstanding|balance|बकाया|बाकी",
        "account_type": r"type|kind|variant|प्रकार",
        "account_opened": r"open|खोला",
        "balance": r"balance|money|paisa|पैस|बैलेंस|राशि|how much|कितन",
        "balances": r"balance|पैस|बैलेंस",
        "transactions": r"transactions?|history|लेनदेन|लेन-देन",
        "last_debit": r"debit|कट|डेबिट",
        "cc_available": r"limit|लिमिट|सीमा",
        "cc_payment": r"owe|dues?|outstanding|pay|बकाया|बाकी|देना",
        "statement": r"statement|bill|बिल|स्टेटमेंट",
        "debit_status": r"status|active|blocked|स्थिति|चालू",
        "switches": r"atm|pos|ecom|swipe|online|enabled|control|एटीएम|दुकान|ऑनलाइन",
    }
    return field in patterns and bool(re.search(patterns[field], q))
