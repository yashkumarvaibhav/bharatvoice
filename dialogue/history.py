"""Local statement filters. Only structured constraints go to Control."""

import calendar
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from app.contracts import Entities
from dialogue.amounts import STRICT, WEEK, mention
from dialogue.answers import say
from dialogue.session import Request

MONTHS = {
    m.lower(): i
    for names in (
        calendar.month_name,
        calendar.month_abbr,
        [
            "x",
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
    for i, m in enumerate(names)
    if i
}
MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
CREDIT = r"\bcredit(?:ed|s)?\b|incoming|received|inflow|क्रेडिट|जमा|आया|आए"
DEBIT = r"\bdebit(?:ed|s)?\b|deduct|withdraw|spent|outgoing|डेबिट|कट[ेाीौ]|निकासी|खर्च|\bkat[ai e]"
LATEST = r"\b(last|latest|recent|aakhri|akhri)\b|आखि?री|अंतिम|हाल का"
SALARY = r"salary|payroll|wages|वेतन|तनख्वाह|tankh?wa"
TRANSACTION = r"transactions?|entries|statement history|लेन[ -]?देन|ट्रांजैक्शन"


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
    if m := re.search(r"\b(\d\d?)/(\d\d?)\b", q):
        day = date(today.year, int(m[2]), int(m[1]))
        return day, day
    if re.search(r"last week|पिछले हफ्ते", q):
        end = today - timedelta(days=today.weekday() + 1)
        return end - timedelta(days=6), end
    return None, None


def lookup(q, today, slot, label):
    """No product tariffs, card settings or balance-after-payment arithmetic."""
    if re.search(
        r"\b(?:enable|disable|block|limits?|annual|rate|eligible|per transaction|charges apply|emi|loan|declin\w*)\b|कार्ड पर|लोन|किस्त",
        q,
    ):
        return
    refund = re.search(r"refund|रिफंड|पैसे वापस", q)
    charge = re.search(r"charge|fee|शुल्क", q) and re.search(
        DEBIT + r"|charged|posted|कटा|लगा|bank charge|मेरे खाते|latest|last |deduction", q
    )
    salary = re.search(SALARY, q) and not re.search(
        r"salary account|salary a/c|वेतन खाता|balance|बैलेंस", q
    )
    upi = re.search(r"upi|यूपीआई", q)
    debit = re.search(DEBIT, q)
    credit = re.search(CREDIT, q)
    latest = re.search(LATEST, q)
    txn = re.search(TRANSACTION, q)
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
    money = mention(q)
    if m := re.search(
        r"(?:₹|rs\.?|inr)\s*(\d[\d,]*\d|\d)\b|\b(\d[\d,]*)\s*(?:rupees?|रुपये|rupaye)", q
    ):
        amount = int((m[1] or m[2]).replace(",", ""))
    else:
        amount = money[1] if money and not (start and str(start.year) in q) else None
    if amount and amount > 99999999:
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
        or re.search(r"payment|paid|transfer|भेज|purchase|withdrawal", q)
    ):
        return
    if re.search(r"disput|twice|दो बार|fail|fraud|recogn|अनधिकृत|याद नहीं", q):
        return
    if STRICT.search(q) and (txn or debit or credit):
        if (
            not start
            or not amount
            or re.search(r"at least|equal|not above|below|under|से कम|नहीं|\d+\.\d", q)
        ):
            return Request(intent="history_details")
        return Request(
            intent="large_transactions",
            entities=Entities(
                **target,
                start=start,
                end=end,
                above=amount,
                direction="Debit" if debit else "Credit" if credit else None,
            ),
        )
    if salary and (credit or latest or start or re.search(r"arriv|aayi|आई", q)):
        kind = (
            "salary_credit"
            if start and not re.search(r"last salary|latest salary", q)
            else "salary_latest"
        )
        return Request(
            intent=kind,
            entities=Entities(**target, start=start, end=end, amount=amount),
        )
    if upi and re.search(r"total|sum|spent|spend|खर्च|कुल|kitna", q):
        return Request(
            intent="upi_total",
            entities=Entities(**target, start=start or date.min, end=end or today),
        )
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
        and not txn
        and re.search(r"sender|\bfrom\b|के नाम|किसने", q)
        and not (start and re.search("from [0-9]", q))
    ):
        return Request(intent="sender")
    category = None
    if refund:
        category = "refund"
    elif charge:
        category = "charge"
    elif re.search(
        r"merchant|restaurant|store|shop|दुकान|successful|payment status|(?:paid|payment|purchase|transaction|debit)\b.{0,45}\b(?:at|to) (?!atm|the atm)[a-z]",
        q,
    ) and (txn or amount or re.search("payment|paid", q)):
        if amount:
            return Request(
                intent="transactions",
                entities=Entities(
                    **target, start=start, end=end, amount=amount, category="merchant"
                ),
            )
        return Request(intent="merchant_status")
    elif upi and not (txn or debit or credit or amount or start):
        return
    elif upi:
        category = "upi"
    elif not (
        (txn or debit or credit)
        and (start or latest or amount or re.search("history|statement", q))
    ):
        return
    if not category:
        for key, pattern in (
            ("atm", r"\batm\b|एटीएम"),
            ("cash", "cash deposit"),
            ("imps", "imps"),
            ("neft", "neft"),
            ("interest", "interest|ब्याज"),
            ("dividend", "dividend"),
            ("purchase", "pos purchase"),
        ):
            if re.search(pattern, q):
                category = key
                break
    if not category and debit and credit:
        return Request(intent="history_details")
    if re.search(r"under|below|at least|less than|से कम|\d+\.\d", q):
        return Request(intent="history_details")
    if latest and debit and not (amount or category or start):
        return Request(intent="last_debit", entities=Entities(**target))
    direction = (
        "Credit" if refund or credit else "Debit" if charge or debit or upi else None
    )
    return Request(
        intent="transactions",
        entities=Entities(
            **target,
            start=start,
            end=end,
            direction=direction,
            amount=amount,
            category=category,
            latest=True if latest and not start else None,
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
    if e.category == "merchant":
        absent = "no_matching_records" in decision.gaps
        return say(
            lang,
            "clarify",
            (
                "No matching debit on the dates recorded. "
                if absent
                else "A debit matches the amount. "
            )
            + "Merchant and status are unavailable. Can you confirm the date?",
            ("दर्ज तारीखों पर ऐसा डेबिट नहीं मिला। " if absent else "रकम से मिलता डेबिट है। ")
            + "दुकान और स्थिति दर्ज नहीं हैं। तारीख बताएँगे?",
            (
                "Recorded dates par match nahi mila. "
                if absent
                else "Amount se debit match hua. "
            )
            + "Merchant aur status nahi hain. Date confirm karenge?",
            "Payments",
        )
    if kind == "merchant_status":
        return say(
            lang,
            "clarify",
            "Merchant and payment status aren't recorded. What was the payment date?",
            "दुकान और भुगतान की स्थिति दर्ज नहीं हैं। भुगतान की तारीख क्या थी?",
            "Merchant aur status record mein nahi hain. Payment ki date kya thi?",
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
    if e.category == "refund" and (not e.amount or not e.start):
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
        return say(
            lang,
            "read",
            "No match on the dates recorded. This history is incomplete.",
            "दर्ज तारीखों पर कोई मिलान नहीं मिला। रिकॉर्ड अधूरे हैं।",
            "Recorded dates par match nahi mila. History incomplete hai.",
            team,
        )
    try:
        if kind.startswith("salary_"):
            data = "Salary Credit " + ", ".join(
                str(date.fromisoformat(str(d))) for d in f["dates"]
            )
        elif kind == "upi_total":
            data = f"UPI debit ₹{int(f['recorded_upi_debits'])}"
        else:
            rows = f["transactions"]
            if e.latest or (
                kind == "transactions"
                and not (
                    e.start
                    or e.end
                    or e.amount
                    or e.above is not None
                    or e.category
                    or e.direction
                )
            ):
                rows = rows[:1]
            lines = []
            for row in rows:
                when = date.fromisoformat(str(row["txn_date"]))
                amount = Decimal(str(row["amount"]))
                desc, direction = row["description"], row["txn_type"]
                if (
                    direction not in {"Credit", "Debit"}
                    or not re.fullmatch(r"[A-Za-z /&-]{2,50}", desc)
                    or not amount.is_finite()
                    or amount < 0
                ):
                    return None
                lines.append(f"{when}, {direction}, {desc}, ₹{amount}")
            if not lines:
                return None
            data = ". ".join(lines)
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
            f"In the available records, {data}. History is incomplete.",
            f"उपलब्ध रिकॉर्ड में {data}। रिकॉर्ड अधूरे हैं।",
            f"Available records mein {data}. History incomplete hai.",
            team,
        )
    except (ValueError, TypeError, KeyError, InvalidOperation):
        return None
