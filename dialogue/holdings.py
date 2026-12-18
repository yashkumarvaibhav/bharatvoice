"""Typed personal read intents and bounded formatting of Control projections."""

import re
from decimal import InvalidOperation

from app.contracts import Entities
from dialogue.answers import say
from dialogue.personal_speech import (
    choose,
    day,
    holdings,
    listing,
    schedule,
    totals,
)
from dialogue.personal_speech import number as grouped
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
        return grouped(fields[key])

    def spoken(text, team=None):
        return say(lang, "read", text, text, text, team)

    try:
        if kind == "balances":
            values = []
            for item in fields["accounts"]:
                if not re.fullmatch("[0-9]{4}", item["last4"]) or not re.fullmatch(
                    r"\d+(?:\.\d+)?", str(item["balance"])
                ):
                    raise ValueError
                label = item["last4"]
                value = grouped(item["balance"])
                values.append(
                    choose(
                        lang,
                        f"Your account ending {label} has ₹{value}.",
                        f"{label} वाले खाते में ₹{value} हैं।",
                        f"{label} wale account mein ₹{value} hain.",
                    )
                )
            return spoken(" ".join(values))
        if kind == "secondary_balance":
            amount = number("balance")
            return say(
                lang,
                "read",
                f"Your second account has ₹{amount}. I can't see any details of pending charges.",
                f"दूसरे खाते में ₹{amount} हैं। लंबित शुल्क की जानकारी नहीं है।",
                f"Doosre account mein ₹{amount} hain. Pending charges ki details nahi dikh rahi hain.",
                "Accounts",
            )
        if kind == "products":
            return spoken(holdings(fields, lang))
        if kind in {"deposits", "deposits_loans", "masked_summary"}:
            return spoken(totals(fields, lang), "Accounts" if decision.gaps else None)
        if kind == "largest":
            value = number("balance")
            if not re.fullmatch("[0-9]{4}", fields["last4"]):
                raise ValueError
            label = fields["last4"]
            return say(
                lang,
                "read",
                f"Your highest savings balance is ₹{value}, in the account ending {label}. I can't rank individual loans.",
                f"{label} वाले बचत खाते में सबसे ज़्यादा पैसे हैं, ₹{value}। अलग-अलग लोन की जानकारी नहीं है।",
                f"{label} wale account mein sabse zyada savings hain, ₹{value}. Alag alag loans ki details nahi hain.",
                "Loans",
            )
        if kind == "upcoming":
            dates = " ".join(
                schedule(lang, k, v) for k, v in fields["recorded_dates"].items()
            )
            return spoken(
                (
                    dates
                    or choose(
                        lang,
                        "I can't see any dates coming up in the next seven days.",
                        "अगले सात दिनों में कोई तारीख दर्ज नहीं है।",
                        "Agle saat din mein koi date nahi dikh rahi.",
                    )
                )
                + choose(
                    lang,
                    " I can't check other scheduled payments.",
                    " बाकी भुगतानों की जानकारी नहीं है।",
                    " Baaki payments ka schedule nahi dikh raha.",
                ),
                "Accounts",
            )
        if kind in {"cc_payment", "cc_dues", "cc_available"}:
            value = number("cc_outstanding")
            if kind == "cc_available":
                limit = number("cc_limit")
                return say(
                    lang,
                    "read",
                    f"Your assigned limit is ₹{limit} and your outstanding balance is ₹{value}. I can't see your available limit.",
                    f"आपकी सीमा ₹{limit} है और ₹{value} बकाया हैं। उपलब्ध सीमा दर्ज नहीं है।",
                    f"Aapki limit ₹{limit} hai aur ₹{value} baaki hain. Available limit nahi dikh rahi.",
                    "Cards",
                )
            due = (
                schedule(lang, "cc_due", fields["cc_due"])
                if fields.get("cc_due")
                and "inconsistent_credit_dates" not in decision.gaps
                else choose(
                    lang,
                    "I can't confirm the due date.",
                    "भुगतान की तारीख की पुष्टि नहीं हो पाई।",
                    "Due date confirm nahi ho paayi.",
                )
            )
            return say(
                lang,
                "read",
                f"Your credit card outstanding balance is ₹{value}. {due} I can't see the statement total or minimum due.",
                f"आपके क्रेडिट कार्ड पर ₹{value} बाकी हैं। {due} बिल की कुल और न्यूनतम राशि दर्ज नहीं हैं।",
                f"Aapke credit card par ₹{value} baaki hain. {due} Statement total aur minimum due nahi dikh rahe hain.",
                "Cards",
            )
        if kind == "fd_summary":
            amount = number("fd_balance")
            return read(
                f"Your fixed deposit balance is ₹{amount}.",
                f"आपकी एफडी में ₹{amount} हैं।",
                f"Aapki FD mein ₹{amount} hain.",
            )
        if kind == "fd_rate":
            rate = number("fd_rate_pct")
            return read(
                f"Your fixed deposit earns {rate}% interest.",
                f"आपकी एफडी की ब्याज दर {rate}% है।",
                f"Aapki FD ka interest rate {rate}% hai.",
            )
        if kind == "loan_outstanding":
            amount = number("loan_balance")
            return read(
                f"Your outstanding loan balance is ₹{amount}.",
                f"आपके लोन पर ₹{amount} बाकी हैं।",
                f"Aapke loan par ₹{amount} baaki hain.",
            )
        if kind in {"emi_due", "emi_funding"} and "emi_amount" in fields:
            amount = number("emi_amount")
            when = day(fields["emi_due"], lang)
            sentence = choose(
                lang,
                f"Your EMI of ₹{amount} is scheduled for {when}.",
                f"आपकी ₹{amount} की किस्त की तारीख {when} है।",
                f"Aapki ₹{amount} ki EMI {when} ko due hai.",
            )
            if kind == "emi_funding":
                return spoken(
                    sentence
                    + choose(
                        lang,
                        " I can't guarantee that the payment will go through.",
                        " भुगतान की गारंटी नहीं दे सकती।",
                        " Payment ki guarantee nahi de sakti.",
                    ),
                    "Loans",
                )
            return spoken(sentence)
        if kind == "emi_remaining":
            left = number("emis_left")
            return read(
                f"You have {left} EMIs remaining.",
                f"आपकी {left} किस्तें बाकी हैं।",
                f"Aapki {left} EMIs baaki hain.",
            )
        if kind == "emi_counts":
            paid, left = number("emis_paid"), number("emis_left")
            return read(
                f"You've paid {paid} EMIs and have {left} remaining.",
                f"आपने {paid} किस्तें भर दी हैं और {left} बाकी हैं।",
                f"Aapne {paid} EMIs bhar di hain aur {left} baaki hain.",
            )
        if kind in {"cc_dates", "cc_bill_date"}:
            keys = ("cc_bill", "cc_due") if kind == "cc_dates" else ("cc_bill",)
            dates = []
            missing = False
            for key in keys:
                if fields.get(key) and "inconsistent_credit_dates" not in decision.gaps:
                    dates.append(schedule(lang, key, fields[key]))
                else:
                    missing = True
                    dates.append(
                        choose(
                            lang,
                            *(
                                "I can't confirm the bill date.",
                                "बिल की तारीख की पुष्टि नहीं हो पाई।",
                                "Bill date confirm nahi ho paayi.",
                            )
                            if key == "cc_bill"
                            else (
                                "I can't confirm the payment due date.",
                                "भुगतान की तारीख की पुष्टि नहीं हो पाई।",
                                "Payment due date confirm nahi ho paayi.",
                            ),
                        )
                    )
            return spoken(" ".join(dates), "Cards" if missing else None)
        if kind == "statement":
            return spoken(
                schedule(lang, "cc_bill", fields["cc_bill"])
                + choose(
                    lang,
                    " I can't see earlier payments.",
                    " पिछले भुगतान की जानकारी नहीं है।",
                    " Pichhli payments nahi dikh rahi hain.",
                ),
                "Cards",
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
                state = choose(
                    lang,
                    *{
                        "TEMPORARY": (
                            "temporarily blocked",
                            "कुछ समय के लिए ब्लॉक है",
                            "temporarily blocked hai",
                        ),
                        "PERMANENT": (
                            "permanently blocked",
                            "स्थायी रूप से ब्लॉक है",
                            "permanently blocked hai",
                        ),
                        "UNBLOCKED": ("unblocked", "ब्लॉक नहीं है", "block nahi hai"),
                    }[fields["block_state"]],
                )
                return read(
                    f"Your debit card ending {label} is {state}.",
                    f"{label} वाला डेबिट कार्ड {state}।",
                    f"{label} wala debit card {state}.",
                )
            flags = []
            for channel in ("pos", "atm", "ecom"):
                if type(fields.get(channel)) is bool:
                    status = (
                        choose(lang, "enabled", "चालू", "on")
                        if fields[channel]
                        else choose(lang, "disabled", "बंद", "off")
                    )
                    flags.append(f"{channel.upper()} {status}")
            if flags:
                text = listing(flags, lang)
                sentence = choose(
                    lang,
                    f"Your debit card ending {label} has {text}.",
                    f"डेबिट कार्ड {label} पर {text} है।",
                    f"Debit card {label} par {text} hai.",
                )
                if kind == "pos_status":
                    return spoken(
                        sentence
                        + choose(
                            lang,
                            " I can't see why the payment was declined.",
                            " भुगतान रुकने की वजह दर्ज नहीं है।",
                            " Payment decline hone ki wajah nahi dikh rahi.",
                        ),
                        "Cards",
                    )
                return spoken(sentence)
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
