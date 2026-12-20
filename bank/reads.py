"""SIMULATED. Only owner-constrained queries and explicit output projections."""

from psycopg.rows import dict_row

from app.calendar import as_of
from app.contracts import facts, result
from app.projections import PERSONAL, SWITCHES

SAVINGS = {
    "balance",
    "balances",
    "secondary_balance",
    "available_difference",
    "minimum",
    "benefits",
    "salary_account",
    "maintenance",
    "account_type",
    "account_opened",
    "fee_debit",
    "salary_card",
    "salary_selection",
}
HISTORY = {
    "transactions",
    "large_transactions",
    "salary_credit",
    "salary_latest",
    "upi_total",
    "last_debit",
    "unclear_debit",
}
DEBIT = {
    "switches",
    "pos_status",
    "debit_status",
    "debit_products",
    "debit_action",
    "debit_abroad",
    "declines",
}
CREDIT = {
    "cc_summary",
    "cc_payment",
    "cc_dues",
    "cc_posting",
    "cc_available",
    "cc_international",
    "lounge_left",
    "annual_fee",
    "statement",
    "due_first",
    "cc_dates",
    "cc_bill_date",
    "cc_target",
}
GAPS = {
    "history_details": "filter",
    "account_opened": "account_opening_date",
    "salary_account": "salary_designation",
    "salary_selection": "salary_designation",
    "maintenance": "average_balance_history",
    "fee_debit": "fee_ledger",
    "salary_card": "salary_and_card_link",
    "fd_active": "opening_date_and_status",
    "fd_first": "itemised_deposits",
    "fd_payout": "maturity_proceeds",
    "fd_renewal": "renewal_instruction",
    "fd_break": "closure_quote",
    "emi_paid": "settlement_status",
    "loan_split": "product_split",
    "emi_change": "prior_schedule",
    "emi_failure": "failure_reason",
    "loan_charges": "fee_ledger",
    "loan_offer": "loan_offer_history",
    "foreclosure": "payoff_quote",
    "closure_quote": "payoff_quote",
    "cc_posting": "payment_history",
    "cc_international": "permissions",
    "lounge_left": "visit_history",
    "annual_fee": "waiver_history",
    "cc_target": "credit_controls",
    "debit_abroad": "international_flag",
    "declines": "decline_log",
    "merchant_status": "merchant_and_outcome",
    "beneficiary": "recipient_receipt",
    "refund": "retailer_reference",
    "sender": "sender",
    "inactive": "inactive_inventory",
}
LIMITS = {
    "fd_list": ("itemised_deposits",),
    "emi_funding": ("funding_guarantee",),
    "cc_payment": ("billed_payable",),
    "cc_dues": ("statement_total", "minimum_due"),
    "cc_available": ("usable_limit",),
    "statement": ("previous_payment",),
}


def _debit(cur, cif, intent, label, channels):
    cards = cur.execute(
        """SELECT d.last4,c.block_state,c.pos,c.ecom,c.atm FROM debit_card d
        JOIN card_controls c USING(card_id) WHERE cif=%s ORDER BY d.last4""",
        (cif,),
    ).fetchall()
    if label:
        cards = [card for card in cards if card["last4"] == label]
    if not cards:
        return result("NOT_FOUND")
    if len(cards) != 1:
        return result("CHOOSE_CARD", labels=[card["last4"] for card in cards])
    card = cards[0]
    if intent in GAPS:
        return facts(GAPS[intent])
    if intent == "debit_products":
        rows = cur.execute(
            """SELECT DISTINCT debit_product FROM debit_product_candidates
        JOIN debit_card USING(card_id) WHERE cif=%s AND last4=%s ORDER BY debit_product""",
            (cif, card["last4"]),
        )
        return facts(
            "account_link",
            last4=card["last4"],
            candidates=[r["debit_product"] for r in rows],
        )
    keys = {
        "pos_status": ["pos"],
        "switches": channels or SWITCHES,
        "debit_status": ["block_state"],
        "debit_action": [],
    }[intent]
    gaps = ("decline_reason",) if intent == "pos_status" else ()
    return facts(*gaps, last4=card["last4"], **{k: card[k] for k in keys})


def _history(cur, cif, intent, e):
    filters = ["s.cif=%s", "txn_date<=%s"]
    params = [cif, as_of()]
    direction, description = {
        "salary_credit": ("Credit", "Salary Credit"),
        "salary_latest": ("Credit", "Salary Credit"),
        "upi_total": ("Debit", "UPI Transfer"),
        "last_debit": ("Debit", None),
        "unclear_debit": ("Debit", None),
    }.get(intent, (e.direction, None))
    if e.category:
        default_direction, description = {
            "refund": ("Credit", "Refund Credit"),
            "charge": ("Debit", "Bank Charge"),
            "upi": ("Debit", "UPI Transfer"),
            "atm": ("Debit", "ATM Withdrawal"),
            "imps": ("Debit", "IMPS Transfer"),
            "neft": ("Debit", "NEFT Transfer"),
            "interest": ("Credit", "Interest Credit"),
            "dividend": ("Credit", "Dividend Credit"),
            "purchase": ("Debit", "POS Purchase"),
            "cash": ("Credit", "Cash Deposit"),
            "merchant": ("Debit", None),
            "cheque": ("Credit", "Cheque Deposit"),
            "salary": ("Credit", "Salary Credit"),
            "emi": ("Debit", "EMI Debit"),
            "bill": ("Debit", "Bill Payment"),
            "recharge": ("Debit", "Mobile Recharge"),
        }[e.category]
        direction = e.direction or default_direction
        if e.category == "merchant":
            return facts("no_matching_records", "partial_history")
    for condition, value in [
        ("amount=%s", e.amount),
        ("s.slot=%s", e.slot),
        ("right(s.account_no,4)=%s", e.last4),
        ("txn_type=%s", direction),
        ("description=%s", description),
        ("txn_date>=%s", e.start),
        ("txn_date<=%s", e.end),
        ("amount>%s", e.above),
    ]:
        if value is not None:
            filters.append(condition)
            params.append(value)
    rows = cur.execute(
        """SELECT right(s.account_no,4) AS last4,txn_date,description,txn_type,amount
        FROM bank_transaction JOIN savings s USING(account_no) WHERE """
        + " AND ".join(filters)
        + " ORDER BY txn_date DESC,source_row DESC LIMIT %s",
        [*params, e.count],
    ).fetchall()
    if not rows:
        return facts("no_matching_records", "partial_history")
    if intent.startswith("salary_"):
        dates = [r["txn_date"] for r in rows]
        return facts(
            "partial_history", dates=dates[:1] if intent == "salary_latest" else dates
        )
    if intent == "upi_total":
        return facts(
            "partial_history", recorded_upi_debits=sum(r["amount"] for r in rows)
        )
    if intent == "last_debit" or e.latest:
        rows = [r for r in rows if r["txn_date"] == rows[0]["txn_date"]]
        if len(rows) > 1:
            return result("CLARIFY", reason="same_date")
    if intent == "unclear_debit":
        return facts("exact_match_and_rail", "partial_history")
    return facts("partial_history", transactions=rows)


def _relationship(cur, cif, c, accounts, intent, e):
    if intent == "products":
        debit = cur.execute(
            "SELECT last4 FROM debit_card WHERE cif=%s ORDER BY last4", (cif,)
        )
        return facts(
            savings=[(a["last4"], a["account_type"]) for a in accounts],
            debit=[r["last4"] for r in debit],
            credit=c["cc_last4"],
            fd=c["fd_balance"] is not None,
            loan=c["loan_balance"] is not None,
        )
    if intent == "largest":
        largest = max(a["balance"] for a in accounts)
        top = [a["last4"] for a in accounts if a["balance"] == largest]
        if len(top) > 1:
            return result("CLARIFY", reason="equal_balances", labels=top)
        return facts("loan_ranking", last4=top[0], balance=largest)
    if intent == "upcoming":
        gaps = ["other_scheduled_payments"]
        dates = {
            k: c[k]
            for k in ("fd_maturity", "emi_due", "cc_due")
            if c[k] and e.start <= c[k] <= e.end
        }
        if (
            c["cc_due"] is not None
            and c["cc_bill"] is not None
            and c["cc_due"] < c["cc_bill"]
        ):
            dates.pop("cc_due", None)
            gaps.append("inconsistent_credit_dates")
        return facts(*gaps, recorded_dates=dates)
    fields = {
        "recorded_deposits": sum(a["balance"] for a in accounts)
        + (c["fd_balance"] or 0)
    }
    gaps = [] if c["fd_balance"] is not None else ["fd_balance"]
    if intent in {"deposits_loans", "masked_summary"}:
        fields["loan_balance"] = c["loan_balance"]
        if c["loan_balance"] is None:
            gaps.append("loan_balance")
    if intent == "masked_summary":
        fields["cc_outstanding"] = c["cc_outstanding"]
        if c["cc_outstanding"] is None:
            gaps.append("cc_outstanding")
    return facts(*gaps, **fields)


def read(conn, customer, intent, e):
    with conn.cursor(row_factory=dict_row) as cur:
        c = cur.execute(
            """SELECT cif,fd_balance,fd_rate_pct,fd_maturity,loan_balance,emi_amount,
            emis_paid,emis_left,emi_due,cc_last4,cc_type,cc_outstanding,cc_limit,cc_due,cc_bill
            FROM customer JOIN keypad_credential USING(cif) WHERE customer_id=%s""",
            (customer,),
        ).fetchone()
        if not c:
            return result("NOT_FOUND")
        cif = c["cif"]
        if intent == "card_labels":
            if e.card_kind == "credit":
                labels = [c["cc_last4"]] if c["cc_last4"] else []
            elif e.card_kind == "debit":
                labels = [
                    row["last4"]
                    for row in cur.execute(
                        "SELECT last4 FROM debit_card WHERE cif=%s", (cif,)
                    )
                ]
            else:
                return result("DENIED_INPUT")
            if e.last4:
                labels = [label for label in labels if label == e.last4]
            if len(labels) != 1:
                return result("CLARIFY" if labels else "NOT_FOUND")
            return facts(last4=labels[0])
        if intent in DEBIT:
            return _debit(cur, cif, intent, e.last4, e.channels)
        if intent in CREDIT and (
            not c["cc_last4"] or (e.last4 and e.last4 != c["cc_last4"])
        ):
            return result("NOT_FOUND")
        if intent.startswith("fd_") and e.last4:
            return facts("fd_identifier")
        accounts = cur.execute(
            "SELECT slot,last4,balance,account_type FROM savings_labels WHERE cif=%s ORDER BY slot",
            (cif,),
        ).fetchall()
        if intent == "salary_labels":
            return result("CHOOSE_ACCOUNT", labels=[a["last4"] for a in accounts])
        if intent in SAVINGS | HISTORY:
            accounts = [
                a
                for a in accounts
                if (not e.slot or a["slot"] == e.slot)
                and (not e.last4 or a["last4"] == e.last4)
            ]
            if not accounts:
                return result("NOT_FOUND")
            if e.last4 and len(accounts) > 1:
                return result("CLARIFY", reason="non_unique_label")
        if intent in GAPS:
            return facts(GAPS[intent])
        if intent in HISTORY:
            if (e.single_account or e.count) and len(accounts) > 1:
                return result("CHOOSE_ACCOUNT", labels=[a["last4"] for a in accounts])
            return _history(cur, cif, intent, e)
        if intent in SAVINGS:
            if intent == "balances" and len(accounts) == 2:
                return facts(
                    accounts=[
                        {"last4": a["last4"], "balance": a["balance"]} for a in accounts
                    ]
                )
            if len(accounts) != 1 or intent == "balances":
                return result("CHOOSE_ACCOUNT", labels=[a["last4"] for a in accounts])
            a = accounts[0]
            if intent == "account_type":
                return facts(account_type=a["account_type"])
            if intent in {"minimum", "benefits"}:
                return facts("product_terms", account_type=a["account_type"])
            gaps = {
                "secondary_balance": ("pending_fees",),
                "available_difference": ("ledger_balance", "holds", "balance_basis"),
            }
            return facts(*gaps.get(intent, ()), last4=a["last4"], balance=a["balance"])
        if intent in PERSONAL:
            gaps = list(LIMITS.get(intent, ()))
            fields = {}
            for k in PERSONAL[intent]:
                if c[k] is None:
                    gaps.append(k)
                elif (
                    k in {"cc_due", "cc_bill"}
                    and c["cc_due"] is not None
                    and c["cc_bill"] is not None
                    and c["cc_due"] < c["cc_bill"]
                ):
                    if "inconsistent_credit_dates" not in gaps:
                        gaps.append("inconsistent_credit_dates")
                else:
                    fields[k] = c[k]
            if fields and intent in CREDIT:
                fields["last4"] = c["cc_last4"]
            return facts(*gaps, **fields)
        if intent in {
            "products",
            "deposits",
            "deposits_loans",
            "largest",
            "upcoming",
            "masked_summary",
        }:
            return _relationship(cur, cif, c, accounts, intent, e)
        return result("DENIED_INTENT")
