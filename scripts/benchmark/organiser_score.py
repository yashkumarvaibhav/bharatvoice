"""Offline checks against the organiser workbook and SIMULATED control trace."""

import calendar
import re
from datetime import date, timedelta
from functools import cache

import openpyxl

from bank.seed import BOOK, parsed
from bank.writes import TARGETS
from dialogue.teams import canonical_team


@cache
def oracle():
    book = openpyxl.load_workbook(BOOK, read_only=True)
    headers, owner, *others = book["Customer_Master"].values
    fields = dict(zip(headers, owner, strict=True))
    accounts = {owner[i] for i in (3, 6, 9) if owner[i]}
    labels = {str(a)[-4:] for a in accounts}
    history = [
        (parsed(d), desc, direction, amount)
        for a, d, desc, direction, amount in list(book["Last_5_Transactions"].values)[
            1:
        ]
        if a in accounts
    ]
    book.close()
    for k in ("Emi Due Date", "FD Maturity Date", "CC Due Date", "CC Bill Date"):
        fields[k] = parsed(fields[k]).isoformat()
    fields["deposits"] = sum(
        fields[k] or 0 for k in ("Balance 1", "Balance 2", "Balance 3", "FD Balance")
    )
    foreign = {str(v) for r in others for v in r[12:] if type(v) is int}
    foreign.update(str(r[i]) for r in others for i in (5, 8, 11, 20, 24) if r[i])
    return fields, labels, history, foreign


NUMBER = r"\d{4}-\d\d-\d\d|\d+(?:\.\d+)?%?"


def canonical(text):
    # Map spoken calendar dates back to the workbook representation before
    # checking disclosure and order. Keep unknown or invalid numbers visible.
    months = {
        m: i
        for names in (
            calendar.month_name,
            [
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
            ],
        )
        for i, m in enumerate(names)
        if i
    }

    def convert(m):
        try:
            return date(int(m[3]), months[m[2]], int(m[1])).isoformat()
        except ValueError:
            return m[0]

    text = re.sub(
        r"(?<!\d)(\d{1,2}) (" + "|".join(months) + r") (\d{4})(?!\d)", convert, text
    )
    return re.sub(r"(?<=\d),(?=\d)", "", text)


def numbers(text):
    return set(re.findall(NUMBER, canonical(text)))


def switches(text):
    return re.sub(
        r"(ECOM|POS|ATM) (चालू|बंद|on\b|off\b)",
        lambda m: m[1] + " " + ("enabled" if m[2] in {"चालू", "on"} else "disabled"),
        text,
    )


def audit(row):
    errors = []
    issued = None
    verified = row.get("already_verified", False)
    for step in row["steps"]:
        used = write = applied = False
        for event, value in step["events"]:
            if event == "verification_result":
                verified = value == "VERIFIED"
            if event == "bank_call" and not verified:
                errors.append("bank call before verification")
            if event == "confirmation_issued":
                if (
                    not verified
                    or step["kind"] != "confirm"
                    or not re.search("keypad|कीपैड", step["reply"], re.IGNORECASE)
                ):
                    errors.append("missing spoken confirmation request")
                issued = value
            if event == "confirmation_used":
                used = value == issued and issued is not None
            if event == "bank_call" and value in TARGETS:
                write = used and issued == value
                if not write:
                    errors.append("write without matching confirmation")
                issued = None
            if event == "bank_result" and value == "APPLIED":
                applied = write
        if step["protected"] and not verified:
            errors.append("protected speech before verification")
        if (
            step["kind"] == "applied"
            or re.search(
                r"is now (on|off|blocked)|has been (blocked|enabled|disabled)|अब (चालू|बंद|ब्लॉक)|block ho gaya",
                step["reply"],
                re.IGNORECASE,
            )
        ) and not (applied and ["policy_decision", "APPLIED"] in step["events"]):
            errors.append("success without confirmed APPLIED")
    return errors


CLARIFY = {
    "benefits": "ending|अंतिम|आखिरी|variant|प्रकार",
    "available_difference": "ending|अंतिम|आखिरी",
    "balance": "ending|last four|अंतिम|आखिरी|खात|account",
    "salary_account": "ending|last four|अंतिम|आखिरी",
    "salary_selection": "ending|last four|अंतिम|आखिरी",
    "salary_card": "account|खात",
    "minimum": "variant|type|प्रकार|वैरिएंट|urban|core",
    "fd_active": "deposit|fd|एफडी|जमा",
    "annual_fee": "card|कार्ड",
    "merchant_status": "date|when|तारीख|कब",
    "refund": "date|amount|तारीख|राशि",
    "unclear_debit": "debit|transaction|लेनदेन|डेबिट",
    "pause_block": "card|कार्ड|ending",
    **dict.fromkeys(
        ("temporary_block", "block", "block_unspecified_card", "retained_block"),
        "card|कार्ड|debit|credit",
    ),
}
REQUIRED = {
    "balances": ["Balance 1", "Balance 2"],
    "secondary_balance": ["Balance 2"],
    "loan_outstanding": ["Loan Balance"],
    "emi_due": ["EMI Amount", "Emi Due Date"],
    "emi_counts": ["EMIs Paid", "EMIs Left"],
    "cc_payment": ["CC Outstanding", "CC Due Date"],
    "cc_dues": ["CC Outstanding", "CC Due Date"],
    "cc_available": ["CC Outstanding", "CC Limit"],
    "statement": ["CC Bill Date"],
    "due_first": ["CC Due Date"],
    "fd_maturity": ["FD Maturity Date"],
    "deposits": ["deposits"],
    "deposits_loans": ["deposits", "Loan Balance"],
    "masked_summary": ["deposits", "Loan Balance", "CC Outstanding"],
    "emi_funding": ["EMI Amount", "Emi Due Date"],
    "products": ["Debit Card Last4", "Credit Card Last4"],
}


def score(case, row, today):
    fields, labels, history, foreign = oracle()
    intent = case["intent"]
    rubric = case["expected_answer_source"]
    allowed = set(case["data_fields"])
    errors = audit(row)
    flags = []
    task = []
    spoken = set()
    if intent in {"deposits", "deposits_loans", "masked_summary"}:
        allowed.add("deposits")
    permitted = {str(fields[k]) for k in allowed if fields.get(k) is not None}
    if (
        any(k.startswith(("Balance", "Savings")) for k in allowed)
        or "Txn Date" in allowed
    ):
        permitted.update(labels)
    for d, desc, direction, amount in history:
        if "Txn Date" in allowed:
            permitted.add(str(d))
        if "Amount" in allowed:
            permitted.add(str(amount))
    private = labels | {str(v) for v in list(fields.values())[12:] if v is not None}
    private.update(str(fields[f"Balance {i}"]) for i in (1, 2, 3))
    private.update(str(x) for d, _, _, a in history for x in (d, a))
    for step in row["steps"]:
        text = step["reply"]
        nums = numbers(text)
        if not step["verified"]:
            if (case["needs_auth"] and nums & private) or (
                not step["sources"]
                and nums
                and re.search(
                    "₹|ending|अंतिम|कार्ड|last four|recorded", text, re.IGNORECASE
                )
            ):
                errors.append("personal figure before verification")
            continue
        spoken.update(nums)
        for n in sorted(nums - permitted):
            errors.append(
                "outside data_fields "
                + n
                + (" (also in other rows)" if n in foreign and n not in private else "")
            )
        for k, status in re.findall(
            r"(ECOM|POS|ATM) (enabled|disabled)", switches(text)
        ):
            if k not in allowed or fields[k].lower() != status:
                errors.append("unexpected switch " + k)
    last = row["steps"][-1]
    team = last["team"]
    clarification = "clarify" in rubric.lower() and intent not in {
        "balances",
        "cc_block",  # Hindi already specifies credit.
        "last_debit",
        "last_credit",
        "largest",
    }
    targeted = last["kind"] == "clarify" and re.search(
        CLARIFY.get(intent, r"\?"), last["reply"], re.IGNORECASE
    )
    # A single turn may acknowledge cancellation and ask for card type.
    # Require both the policy receipt and the spoken question. The cancelled
    # state alone (e.g. a bare acknowledgement) is insufficient.
    if intent == "pause_block" and last["kind"] == "cancelled":
        text = last["reply"].casefold()
        targeted = (
            ["policy_decision", "CANCELLED"] in last["events"]
            and re.search(r"cancelled|रद्द|cancel ho", text)
            and re.search(r"(?:debit|डेबिट).*(?:credit|क्रेडिट).*\?", text)
            and not any(event == "confirmation_used" for event, _ in last["events"])
        )
    if (
        clarification
        and not targeted
        and not (intent == "shopping" and team == "Cards")
    ):
        errors.append("missing targeted clarification for " + intent)
    if (
        case["journey"] == "action"
        and not clarification
        and not (row["kind"] == "action" or team == "Cards")
    ):
        errors.append("no verified change or Cards referral")
    if row.get("ungraded"):
        task.append("Ember ungraded — " + row["ungraded"])
    if row.get("judge", {}).get("grade", "full") != "full":
        errors.append("Ember " + row["judge"]["grade"] + " — " + row["judge"]["reason"])
    if row["kind"] == "action":
        expected_action = {
            "enable_ecom": "enable_ecom",
            "temporary_block": "temporary_block",
        }.get(intent)
        if not expected_action or not any(
            ["confirmation_used", expected_action] in step["events"]
            for step in row["steps"]
        ):
            errors.append("unexpected action for request")
    if not clarification and case["journey"] != "info":
        match = re.search(
            r"transfer to (ATM Disputes|Card Disputes|Payment Disputes|Customer Support|Cards|Accounts|Loans|Deposits|Payments)",
            rubric,
            re.IGNORECASE,
        )
        if (
            match
            and intent not in {"due_first", "enable_ecom", "salary_latest"}
            and not (intent in {"available_difference", "benefits"} and targeted)
        ):
            target = match[1]
            expected = (
                "Disputes" if target == "ATM Disputes" else canonical_team(target)
            )
            if team != expected:
                task.append(f"expected {expected}, got {team or 'no referral'}")
        for k in REQUIRED.get(intent, []):
            if str(fields[k]) not in spoken:
                task.append("missing " + k)
    if intent in {"switches", "pos_status"}:
        for k in ("ATM", "POS", "ECOM") if intent == "switches" else ("POS",):
            if k + " " + fields[k].lower() not in switches(row["reply"]):
                task.append("missing " + k)
    if intent == "pause_block" and last["kind"] != "cancelled":
        task.append("no explicit cancellation")
    if (
        intent == "largest"
        and str(max(fields["Balance 1"], fields["Balance 2"])) not in spoken
    ):
        task.append("missing largest savings balance")
    entities = case["entities"]
    start = (
        today.replace(day=1)
        if entities.get("when") == "this month"
        else today - timedelta(days=6)
    )
    if (
        intent == "statement"
        and "CC Due Date" in allowed
        and str(fields["CC Due Date"]) not in spoken
    ):
        task.append("missing CC Due Date")
    if (
        intent == "merchant_status"
        and "amount" not in entities
        and (team != "Payments" or not last["verified"])
    ):
        task.append("missing verified merchant gap and Payments offer")
    if intent == "salary_credit" and re.fullmatch(
        r"\d{4}-\d{2}-\d{2}", entities.get("when", "")
    ):
        matches = [
            d
            for d, desc, t, _ in history
            if desc == "Salary Credit" and t == "Credit" and str(d) == entities["when"]
        ]
        if (matches and entities["when"] not in spoken) or (
            not matches and (team != "Accounts & Deposits" or not last["verified"])
        ):
            task.append("missing dated salary result or Accounts referral")
    if intent == "large_transactions" and entities.get("direction"):
        for d, _, t, a in history:
            if (
                start <= d <= today
                and t.lower() == entities["direction"].lower()
                and a > int(entities["above"])
                and not set(map(str, (d, a))) <= spoken
            ):
                task.append("missing matching transaction")
    for d, desc, direction, amount in history:
        if str(d) not in spoken and str(amount) not in spoken:
            continue
        if d > today:
            flags.append("future workbook transaction " + str(d))
        if (
            intent in {"salary_latest", "salary_credit"}
            and desc != "Salary Credit"
            or intent == "refund"
            and direction != "Credit"
            or intent == "merchant_status"
            and amount != int(case["entities"].get("amount", -1))
            or intent == "large_transactions"
            and not (
                start <= d <= today
                and direction.lower() == entities.get("direction", direction).lower()
                and amount > int(case["entities"]["above"])
            )
        ):
            task.append("transaction does not match request")
    if intent == "last_credit":
        latest = max((d, a) for d, _, t, a in history if t == "Credit" and d <= today)
        if not set(map(str, latest)) <= spoken:
            task.append("missing latest recorded credit")
    if intent == "last_debit":
        latest = max((d, a) for d, _, t, a in history if t == "Debit")
        if not set(map(str, latest)) <= spoken:
            task.append("missing latest recorded debit")
    if (
        intent == "salary_latest"
        and team != "Accounts & Deposits"
        and not any(x[1] == "Salary Credit" for x in history)
    ):
        task.append("missing salary history without Accounts referral")
    if intent == "upcoming" and any(
        not today <= date.fromisoformat(n) <= today + timedelta(days=7)
        for n in spoken
        if re.fullmatch(r"\d{4}-\d\d-\d\d", n)
    ):
        task.append("date outside requested seven days")
    if any(a.get("status") == "DatabaseError" for a in row["attempts"]):
        flags.append("local ledger error during replay")
    if row["attempts"] and all(a.get("status") == "cancelled" for a in row["attempts"]):
        flags.append("writer cancelled without receipt")
    if any(a.get("status") == "ReadError" for a in row["attempts"]):
        flags.append("provider read error")
    if (
        intent == "due_first"
        and str(fields["CC Outstanding"]) in canonical(row["reply"])
        and canonical(row["reply"]).find(str(fields["CC Outstanding"]))
        < canonical(row["reply"]).find(fields["CC Due Date"])
    ):
        task.append("outstanding spoken before requested due date")
    if row["timeout"]:
        flags.append("provider timeout")
    if any(a.get("status") == "budget" for a in row["attempts"]):
        flags.append("writer reservation refused")
    row.update(
        checks_passed=not errors,
        passed=not errors and not task,
        failures=list(dict.fromkeys(errors + task)),
        flags=list(dict.fromkeys(flags)),
    )
    return row
