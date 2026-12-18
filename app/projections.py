"""SIMULATED bank projections shared with the closed planner vocabulary."""

PERSONAL = {
    "fd_summary": ("fd_balance", "fd_rate_pct", "fd_maturity"),
    "fd_maturity": ("fd_maturity",),
    "fd_list": ("fd_balance", "fd_maturity"),
    "fd_rate": ("fd_rate_pct",),
    "loan_outstanding": ("loan_balance",),
    "emi_due": ("emi_due", "emi_amount"),
    "emi_funding": ("emi_due", "emi_amount"),
    "emi_counts": ("emis_paid", "emis_left"),
    "emi_remaining": ("emis_left",),
    "cc_summary": ("cc_type", "cc_outstanding", "cc_limit", "cc_due", "cc_bill"),
    "cc_payment": ("cc_outstanding", "cc_due"),
    "cc_dues": ("cc_due", "cc_outstanding"),
    "cc_available": ("cc_limit", "cc_outstanding"),
    "statement": ("cc_bill",),
    "cc_dates": ("cc_bill", "cc_due"),
    "cc_bill_date": ("cc_bill",),
    "due_first": ("cc_due",),
}

SWITCHES = ("ecom", "pos", "atm")
