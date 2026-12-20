"""Local statement filters. Only structured constraints go to Control."""

import calendar
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from app.contracts import Entities
from dialogue.amounts import STRICT, WEEK, mention
from dialogue.answers import Reply, say
from dialogue.personal_speech import HINDI_MONTHS, choose, day, listing, number
from dialogue.session import Request

MONTHS = {
    m.lower(): i
    for names in (
        calendar.month_name,
        calendar.month_abbr,
        HINDI_MONTHS,
    )
    for i, m in enumerate(names)
    if i
}
MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
CREDIT = (
    r"\b(?:credit(?:ed|s)?|incoming|receive(?:d)?|inflow|deposited|came in|come in|money in|got paid|paid into|aaya|aayi|aaye|mile|mila|jama)\b"
    r"|क्रेडिट|जमा|आया|आए|आयी|आई|मिली|मिले|मिला"
)
DEBIT = (
    r"\b(?:debit(?:ed|s)?|paid(?! into)|sent|pay out|outgoing|spent|spend|outflow|money out|went out|go out|kat[aei]?|gaye|gaya|diye|bhej[ae]|nikl[ae])\b"
    r"|deduct|withdraw|डेबिट|कट[ेाीौ]|निकासी|खर्च|भेज|गए|गयी|निकले|दिए"
)
LATEST = (
    r"\b(last|latest|recent|aakhri|akhri|pichhli baar)\b|आखि?री|अंतिम|हाल का|पिछली बार"
)
PAYMENT = r"payments?|purchase|भुगतान|पेमेंट|खरीद"
MERCHANT = (
    r"merchant|restaurant|store|shop\b|caf[eé]|दुकान|कैफे|रेस्तरां|ढाबे|wali payment"
    r"|(?:paid|payment|purchase|transaction|debit|sent|transfer)\b.{0,50}\b(?:at|to) (?!atm|the atm|my account)[a-z\u0900-\u097f]"
    r"|\b(?:at|to) (?!the atm|atm|my account)\w+ .*?(?:paid|payment|purchase)"
    r"|(?:को|पर|\bko|\bpar|\bpe) (?:मैंने |maine )?(?:₹?[\d,]+ )?(?:payment|paid|भुगतान|पेमेंट|पैसे दिए|paise diye)"
)
CATEGORIES = {
    "atm": r"\batm\b|एटीएम|withdraw|निकासी",
    "cash": "cash deposit|नकद जमा|कैश जमा",
    "imps": "imps|आईएमपीएस",
    "neft": "neft|एनईएफटी",
    "interest": "interest|ब्याज",
    "dividend": "dividend|लाभांश",
    "purchase": r"\bpos\b|purchase|खरीद",
    "cheque": "cheque|check deposit|चेक जमा",
    "bill": r"\bbill\b|बिल",
    "recharge": "recharge|रिचार्ज",
    "emi": r"\bemi\b|किस्त|ईएमआई",
    "upi": "upi|यूपीआई",
    "salary": r"salary|payroll|wages|वेतन|तनख्वाह|tankh?wa",
    "refund": r"refund|रिफंड|पैसे वापस",
}
SALARY = CATEGORIES["salary"]
TRANSACTION = r"transactions?|entries|statement history|लेन[ -]?देन|ट्रा[ंन][जज़स]़?[ैे]क्शन|\blen[ -]?den\b"
FIVE = r"(?:5|५|five|paa?nch|पा[ँं]च)"
# Bind only a quantity attached to a posting noun. Keep calendar and money
# expressions intact, even when both occur in the same request.
RECENT_FIVE = re.compile(
    rf"(?<!\w)(?:last|latest|recent|past|aa?khi?ri|pichh?l[aei]|पिछल[ेीा]|आख़?ि?री|अंतिम|लास्ट)\s+{FIVE}\s+"
    rf"(?=(?:(?:debit|credit|incoming|outgoing|डेबिट|क्रेडिट|{'|'.join(CATEGORIES)})\s+)*(?:{TRANSACTION}|debits?\b|credits?\b|डेबिट|क्रेडिट))"
)


def period(q, today):
    if WEEK.search(q):
        return today - timedelta(days=6), today
    if m := re.search(
        r"(?:last|past|पिछले|pichh?le)\s*(\d{1,3})\s*(?:days?|दिन|din)", q
    ):
        if not int(m[1]):
            raise ValueError
        return today - timedelta(days=int(m[1]) - 1), today
    if re.search(r"(?:this|इस|is) (?:month|महीने|mahine)", q):
        return today.replace(day=1), today
    if re.search(r"(?:this|इस|is) (?:week|हफ्ते|सप्ताह|hafte)", q):
        return today - timedelta(days=today.weekday()), today
    if re.search(r"last month|पिछले महीने|pichh?le mahine", q):
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end
    if re.search(r"yesterday|last night|कल|\bkal\b", q):
        day = today - timedelta(days=1)
        return day, day
    if re.search(r"today|this morning|आज|\baaj\b", q):
        return today, today
    matches = list(
        re.finditer(
            rf"(?<!\w)(?:(\d{{1,2}})(?:st|nd|rd|th)? )?({MONTH})(?![a-z])(?: (\d{{1,2}})(?:st|nd|rd|th)?\b)?(?:,? (\d{{4}}))?",
            q,
        )
    )
    if matches:
        days = []
        for m in matches:
            month = MONTHS[m[2]]
            year = int(m[4] or today.year)
            day = m[1] or m[3]
            if not day:
                return date(year, month, 1), date(
                    year, month, calendar.monthrange(year, month)[1]
                )
            days.append(date(year, month, int(day)))
        if days[-1] < days[0]:
            raise ValueError
        return days[0], days[-1]
    if m := re.search(r"\b(\d\d?)/(\d\d?)(?:/(\d{4}))?\b", q):
        day = date(int(m[3] or today.year), int(m[2]), int(m[1]))
        return day, day
    if re.search(r"last week|पिछले हफ्ते", q):
        end = today - timedelta(days=today.weekday() + 1)
        return end - timedelta(days=6), end
    return None, None


def lookup(q, today, slot, label):
    """No product tariffs, card settings or balance-after-payment arithmetic."""
    if not re.search(r"(?:emi|किस्त) (?:debit|कटौती)", q) and re.search(
        r"\b(?:enable|disable|block|limits?|annual|rate|eligible|per transaction|charges apply|emi|loan|declin\w*)\b|कार्ड पर|लोन|किस्त",
        q,
    ):
        return
    if re.search(
        r"\b(?:emis?|instal+ments?|kisht\w*)\b|ईएमआई|किस्त", q
    ) and not re.search(r"transaction|history|लेनदेन|(?:emi|किस्त) (?:debit|कटौती)", q):
        return
    q, matched = RECENT_FIVE.subn("", q, count=1)
    count = 5 if matched else None
    q = re.sub(rf"(?<!\w){FIVE}(?= (?:days?\b|दिन|din\b))", "5", q)
    refund = re.search(CATEGORIES["refund"], q)
    charge = re.search(r"\b(?:charges?|charged|fees?)\b|शुल्क", q) and re.search(
        DEBIT + r"|charged|posted|कटा|लगा|bank charge|मेरे खाते|latest|last |deduction", q
    )
    salary = re.search(SALARY, q) and not re.search(
        r"salary account|salary a/c|वेतन खाता|balance|बैलेंस", q
    )
    upi = re.search(CATEGORIES["upi"], q)
    debit = re.search(DEBIT, q.replace("got paid", ""))
    credit = re.search(CREDIT, q)
    latest = re.search(LATEST, q)
    txn = re.search(TRANSACTION, q)
    payment = re.search(PAYMENT, q)
    categories = [k for k, pattern in CATEGORIES.items() if re.search(pattern, q)]
    if re.search(
        r"charges? (?:for|to)|शुल्क|fees? for|policy|rules?|eligibility|how (?:do|can) i",
        q,
    ) and not (charge or salary):
        return
    if re.search(r"ब्याज|interest", q) and not re.search(
        "credited|interest credit|जमा हुआ|ब्याज जमा", q
    ):
        return
    if re.search(r"\bcard\b|कार्ड", q) and not (upi and debit):
        return
    if re.search(r"balance|बैलेंस", q) and not charge:
        return
    try:
        start, end = period(q, today)
    except ValueError:
        return Request(intent="history_details") if txn or credit or debit else None
    # Remove calendar tokens before finding a price. Never silently drop a second amount.
    prices = re.sub(
        rf"(?:\d{{1,2}}(?:st|nd|rd|th)? )?(?:{MONTH})(?: \d{{1,2}}\b)?(?:,? \d{{4}})?|\d+ (?:days?|दिन|din)|\d+/\d+(?:/\d+)?",
        "",
        q,
    )
    money = mention(prices)
    amounts = re.findall(r"(?<!\d)\d+(?:,\d+)*(?!\d)", prices)
    amount = int(amounts[0].replace(",", "")) if len(amounts) == 1 else None
    if money and re.search(r"lakh|lac|thousand|hazaar|हज़?ार|लाख", prices):
        amount = money[1]
    if amount is not None and amount > 99999999:
        return Request(intent="history_details")
    target = {"slot": slot, "last4": label}
    if not (
        txn
        or debit
        or credit
        or refund
        or salary
        or charge
        or upi
        or payment
        or (categories and (start or latest or amount))
        or re.search("transfer|भेज", q)
    ):
        return
    if re.search(r"disput|twice|दो बार|fail|fraud|recogn|अनधिकृत|याद नहीं", q):
        return
    if upi and debit and re.search("card|कार्ड", q):
        return Request(
            intent="unclear_debit",
            entities=Entities(start=start or date.min, end=end or today),
        )
    if re.search(
        r"recipient|beneficiary|received it|पहुँच|पहुंच|मिले|मिला", q
    ) and re.search(r"transfer|sent|भेज", q):
        return Request(intent="beneficiary")
    if (
        credit
        and not refund
        and re.search(
            r"sender|\bfrom (?!my |the last|last |this |(?:the )?(?:(?:first|second|third|savings?) )?accounts?\b)|के नाम|किसने",
            q,
        )
        and not (start and re.search("from [0-9]", q))
    ):
        return Request(intent="sender")
    if re.search(MERCHANT, q) and (txn or payment or debit or refund or amount):
        return Request(intent="merchant_status")
    # There is no merchant or counterparty column. An unclassified shop
    # payment cannot be established from an amount or a day, even if unique.
    if (
        payment
        and (txn or amount or start or latest)
        and not categories
        and not charge
        and not credit
    ):
        return Request(intent="merchant_status")
    if not (txn or debit or credit or categories or charge):
        return
    if not (
        count
        or start
        or latest
        or amount is not None
        or STRICT.search(q)
        or salary
        or refund
        or re.search(r"history|statement", q)
    ):
        return
    if not start and re.search(
        r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|on the \d|last year|ago)\b|\d(?:st|nd|rd|th)\b|परसों|दिन पहले",
        q,
    ):
        return Request(intent="history_details")
    if len(amounts) > 1 or re.search(
        r"under|below|at least|less than|not (?:above|over|more than)|or (?:equal|above|more)|से कम|बराबर|या अधिक|\d+\.\d|before |after |since |between |से पहले|के बाद",
        q,
    ):
        return Request(intent="history_details")
    if len(categories) > 1 or (debit and credit):
        return Request(intent="history_details")
    category = "charge" if charge else categories[0] if categories else None
    if not category and re.search(
        r"rtgs|wallet|rent|insurance|grocery|fuel|tax\b|shopping|किराया", q
    ):
        return Request(intent="history_details")
    direction = "Credit" if credit else "Debit" if debit or payment else None
    if STRICT.search(q):
        if (
            amount is None
            or re.search(
                r"\b(?:fourth|other|another|ending|last four)\b|चौथ|अंतिम अंक|नहीं|[-−]\s*₹?\s*\d",
                q,
            )
            or any(
                "," in value and not re.fullmatch(r"\d{1,3}(?:,\d{2})*,\d{3}", value)
                for value in amounts
            )
        ):
            return Request(intent="history_details")
        if not slot and not label and re.search(r"\baccount\b|खात[ेा](?!ं)", q):
            target["single_account"] = True
        return Request(
            intent="transactions"
            if count or category or not start
            else "large_transactions",
            entities=Entities(
                **target,
                start=start,
                end=end,
                above=amount,
                count=count,
                direction=direction,
                category=category,
            ),
        )
    if salary and not debit and not count:
        return Request(
            intent="salary_credit"
            if start and not re.search("last salary|latest salary", q)
            else "salary_latest",
            entities=Entities(**target, start=start, end=end, amount=amount),
        )
    if (
        upi
        and not count
        and not credit
        and not amount
        and re.search(r"total|sum|spent|spend|खर्च|कुल|kitna", q)
    ):
        return Request(
            intent="upi_total",
            entities=Entities(**target, start=start or date.min, end=end or today),
        )
    # Unknown modifiers (for example a payee name) must not turn
    # a constrained request into an unqualified latest-row read.
    if (
        latest
        and not count
        and not (category or amount or start)
        and re.search(
            r"\b(?!(?:last|recent|latest|credit|debit|a|the|my|account|savings|saving|incoming|outgoing|credited|debited|card|cash|which|what|was|that|only|me|mera|meri|mere|ka|ki)\b)[a-z]+ (?:transaction|debit|credit)\b",
            q,
        )
    ):
        return Request(intent="history_details")
    if latest and debit and not count and not (amount or category or start):
        return Request(intent="last_debit", entities=Entities(**target))
    # "last seven days" describes a window, not a request for a single row.
    newest = re.search(
        LATEST, re.sub(r"last (?:month|week|night|(?:seven|\d+) days?)", "", q)
    )
    if not (count or start or category or direction or amount or newest):
        return Request(intent="history_details")
    return Request(
        intent="transactions",
        entities=Entities(
            **target,
            start=start,
            end=end,
            direction=direction,
            amount=amount,
            category=category,
            count=count,
            latest=True if newest and not count else None,
        ),
    )


def response(lang, request, decision):
    kind, e = request.intent, request.entities
    f = decision.fields
    if kind not in {
        "transactions",
        "last_debit",
        "large_transactions",
        "salary_credit",
        "salary_latest",
        "upi_total",
        "merchant_status",
        "unclear_debit",
        "beneficiary",
        "sender",
        "history_details",
    }:
        return
    if decision.code == "CLARIFY" or kind == "history_details":
        return say(
            lang,
            "clarify",
            "Which transaction date, amount and direction should I check?",
            "किस तारीख, राशि और डेबिट या क्रेडिट की जाँच करूँ?",
            "Kaunsi date, amount aur debit ya credit check karun?",
            "Accounts",
        )
    if decision.code not in {"OK", "PARTIAL", "DATA_GAP"}:
        return
    if kind == "merchant_status" or e.category == "merchant":
        return say(
            lang,
            "clarify",
            "I can't see a payment to that shop in your recent transactions. Shop names and payment status aren't recorded. What date should Payments check?",
            "हाल के लेनदेन में उस दुकान का भुगतान नहीं दिख रहा। दुकान का नाम और भुगतान की स्थिति दर्ज नहीं हैं। टीम किस तारीख की जाँच करे?",
            "Recent transactions mein us shop ki payment nahi dikh rahi. Shop ka naam aur payment status record mein nahi hain. Payments team kaunsi date check kare?",
            "Payments",
        )
    if kind == "unclear_debit":
        return say(
            lang,
            "clarify",
            "I can't confirm the payment method. Which debit amount and account ending?",
            "भुगतान का तरीका स्पष्ट नहीं है। डेबिट की रकम और खाते के अंतिम अंक क्या हैं?",
            "Payment method clear nahi hai. Debit amount aur account ending kya hai?",
            "Payments",
        )
    if kind in {"sender", "beneficiary"}:
        return say(
            lang,
            "read",
            "Sender details and recipient confirmation are not on file.",
            "भेजने वाले का विवरण और प्राप्ति की पुष्टि दर्ज नहीं हैं।",
            "Sender details aur receipt confirmation file mein nahi hain.",
            "Payments",
        )
    if e.category == "refund" and not e.count and (not e.amount or not e.start):
        return say(
            lang,
            "clarify",
            "Retailer references aren't recorded. What refund amount and date should I check?",
            "दुकान का संदर्भ दर्ज नहीं है। रिफंड की राशि और तारीख क्या है?",
            "Retailer ka reference nahi hai. Refund amount aur date kya hai?",
            "Payments",
        )
    team = "Payments" if e.category == "refund" else "Accounts"
    if "no_matching_records" in decision.gaps:
        if e.above is not None:
            return threshold_reply(
                lang,
                choose(
                    lang,
                    "I found no matching transaction in the available records.",
                    "उपलब्ध रिकॉर्ड में ऐसा कोई लेनदेन नहीं मिला।",
                    "Available records mein matching transaction nahi mila.",
                ),
            )
        return say(
            lang,
            "read",
            "I can't see a matching transaction in your recent history. I can only check the transactions on file.",
            "हाल के लेनदेन में ऐसा कोई रिकॉर्ड नहीं दिख रहा। मेरे पास पूरी जानकारी नहीं है।",
            "Recent transactions mein aisa koi record nahi dikh raha. Mere paas poori history nahi hai.",
            team,
        )
    try:
        if kind.startswith("salary_"):
            dates = listing([day(d, lang) for d in f["dates"]], lang)
            data = choose(
                lang,
                f"Your salary was credited on {dates}.",
                f"आपका वेतन {dates} को जमा हुआ।",
                f"Aapki salary {dates} ko credit hui.",
            )
        elif kind == "upi_total":
            total = number(f["recorded_upi_debits"])
            data = choose(
                lang,
                f"Your recorded UPI payments total ₹{total}.",
                f"दर्ज यूपीआई भुगतानों का कुल ₹{total} है।",
                f"Record ke mutabik aapne UPI se ₹{total} kharch kiye.",
            )
        else:
            rows = f["transactions"]
            if kind == "transactions" and not (
                e.latest
                or e.count
                or e.start
                or e.end
                or e.direction
                or e.category
                or e.amount is not None
                or e.above is not None
            ):
                return response(lang, Request(intent="history_details"), decision)
            lines = []
            for row in rows:
                when = day(row["txn_date"], lang)
                amount = Decimal(str(row["amount"]))
                desc, direction = row["description"], row["txn_type"]
                if (
                    direction not in {"Credit", "Debit"}
                    or not re.fullmatch(r"[A-Za-z /&-]{2,50}", desc)
                    or not amount.is_finite()
                    or amount < 0
                ):
                    return None
                if e.above is not None:
                    label = row["last4"]
                    posted = date.fromisoformat(str(row["txn_date"]))
                    if (
                        not isinstance(label, str)
                        or not re.fullmatch(r"[0-9]{4}", label)
                        or e.last4 not in (None, label)
                        or amount <= e.above
                        or e.direction not in (None, direction)
                        or e.start
                        and posted < e.start
                        or e.end
                        and posted > e.end
                    ):
                        return None
                amount = number(amount)
                incoming = direction == "Credit"
                verb = choose(
                    lang,
                    "credited to" if incoming else "debited from",
                    "जमा हुए" if incoming else "कटे",
                    "credit hue" if incoming else "debit hue",
                )
                if e.above is not None:
                    lines.append(
                        choose(
                            lang,
                            f"On {when}, ₹{amount} was {verb} account ending {label} for {desc}.",
                            f"{when} को {label} वाले खाते {'में' if incoming else 'से'} {desc} के लिए ₹{amount} {verb}।",
                            f"{when} ko {label} wale account mein {desc} ke liye ₹{amount} {verb}.",
                        )
                    )
                    continue
                lines.append(
                    choose(
                        lang,
                        f"On {when}, ₹{amount} was {verb} your account for {desc}.",
                        f"{when} को {desc} के लिए ₹{amount} {verb}।",
                        f"{when} ko {desc} ke liye ₹{amount} {verb}.",
                    )
                )
            if not lines or (e.count and len(lines) > e.count):
                return None
            if e.count and len(lines) < e.count:
                n = len(lines)
                lines.insert(
                    0,
                    choose(
                        lang,
                        "Only 1 matching entry is on file."
                        if n == 1
                        else f"Only {n} matching entries are on file.",
                        f"पाँच में से सिर्फ़ {n} लेनदेन का रिकॉर्ड उपलब्ध है।",
                        f"Paanch mein se sirf {n} ka record mila.",
                    ),
                )
            if e.above is not None:
                return threshold_reply(lang, " ".join(lines))
            data = " ".join(lines)
            if (
                kind == "last_debit"
                or e.latest
                or len(lines) == 1
                and not e.category
                and kind == "transactions"
            ):
                team = None
        return say(
            lang,
            "read",
            f"{data} I can only see your recent transactions.",
            f"{data} मुझे सिर्फ़ हाल के लेनदेन दिखते हैं।",
            f"{data} Mujhe sirf recent transactions dikh rahe hain.",
            team,
        )
    except (ValueError, TypeError, KeyError, InvalidOperation):
        return None


def threshold_reply(lang, data):
    # Keep the queue offer actionable even for an empty or single-row result.
    text = choose(
        lang,
        "I can only see limited transaction history. Would you like me to connect you to Accounts for a complete statement?",
        "मेरे पास लेनदेन का सीमित रिकॉर्ड है। पूरे स्टेटमेंट के लिए क्या मैं आपको Accounts से जोड़ूँ?",
        "Mere paas limited transaction history hai. Poore statement ke liye Accounts se jodun?",
    )
    return Reply(lang, "read", f"{data} {text}", queue="Accounts")
