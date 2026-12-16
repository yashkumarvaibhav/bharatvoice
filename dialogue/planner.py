"""Closed SIMULATED proposals. No identifiers or bank results in planner context."""

from typing import get_args

from app.contracts import Action, Intent
from app.projections import PERSONAL, SWITCHES
from dialogue.teams import TEAMS

# Expose only projections with a checked renderer, including multi-field reads.
READS = {
    "account.balance": "balance",
    "account.type": "account_type",
    "account.latest_transaction": "transactions",
    "account.last_debit": "last_debit",
    "card.block_state": "debit_status",
    "card.last_four": "debit_status",
    **{f"card.{k}": "switches" for k in SWITCHES},
}
for operation, group in {
    "emi_due": "loan",
    "emi_counts": "loan",
    "loan_outstanding": "loan",
    "fd_summary": "fd",
    "fd_rate": "fd",
    "fd_maturity": "fd",
    "cc_available": "card",
    "cc_payment": "card",
    "statement": "card",
    "due_first": "card",
}.items():
    for field in PERSONAL[operation]:
        name = field.removeprefix("cc_").removeprefix("fd_")
        name = {
            "emis_left": "emis_remaining",
            "emi_due": "next_due_date",
            "loan_balance": "outstanding",
            "maturity": "maturity_date",
            "rate_pct": "rate",
            "bill": "bill_date",
            "due": "due_date",
        }.get(name, name)
        READS[f"{group}.{name}"] = operation
assert set(READS.values()) <= set(get_args(Intent))
ACTIONS = (*get_args(Action), "block")


def instructions():
    return f"""Plan every part of ONLY the latest caller turn in order. Return one JSON object {{"parts":[...]}}. Each part must have question (exact caller span) and type:
You are also the public writer. Read the entire KB and conversation before declaring anything missing. A fragment continues the previous public subject, including changed amounts, tenure, direction, tier, currency or variant. Carry forward all unchanged conditions and requested figures. Reverse switches inward/outward. Resolve comparisons separately. If unclear ask ONE question, never mark a fragment missing.
Use the standard product when unspecified and state that assumption in the caller's language (regular domestic callable fixed deposit, regular savings, standard personal loan). Only clarify if no default exists and relevant values differ. Generic policies, charges, penalties, fees per unit and relatives' prospective eligibility are public. A customer's own recorded card payment due date is personal. Always include it even in a multipart request. A disputed charge belongs to Disputes, card rewards to Cards.
public: include status answered and claims. Use the row directory BEFORE the KB for every financial figure. Each directory line gives a passage_id then # then numbered cells, separated by /. For each applicable cell write a natural sentence in the caller's language as {{"row_id":"passage_id:cellNumber","say":"..."}}. Use the three literal slots {{product}}, {{attribute}}, {{value}} exactly once each. Code fills product and qualifiers, attribute, full value with unit and frequency. Write only conversational linking words around the slots. Never type a product name, number, fee label, unit, condition, negation or frequency yourself. Vary sentence structure. Examples: "The {{attribute}} for {{product}} is {{value}}.", "{{product}} पर {{attribute}} {{value}} है।", "{{product}} ke liye {{attribute}} {{value}} hai." End in a full stop. Include each side and applicable exception separately. Do not also give an unqualified general price when a specific exception answers the caller. Current caller words take priority over older context. Code computes arithmetic. For a difference or sum include operation "difference" or "sum" on the part, with both row claims together. Use separate parts for different calculations. A dash in a directory entry means read its full text below. For facts without a row use {{"passage_id":"...","quote":"verbatim contiguous text","say":"brief localized answer preserving restrictions"}}. Include full restrictions, age thresholds, locations, exceptions, bases and qualifiers. No offers, greetings, repetition or full reply.
personal: include intent from {", ".join(READS)}. For existing holdings and follow-ups, including implicit ones, resolve against history. Paid instalment count differs from settlement status. Card switches are debit, outstanding/limit/dates credit. Never supply data or ask for verification.
action: include intent from {", ".join(ACTIONS)} for explicit debit changes only. Use block if duration unspecified.
not_in_kb: only for a clearly identified request unsupported after checking the KB. Include team from {", ".join(TEAMS)}. Include unavailable personal fields here too. Never silently omit a gap.
clarify: include clarify (one short question) and options (array of choices).
Use no claims outside public. Retain other conditions but replace changed ones, including customer category, product and withdrawal rights (giving up early withdrawal means non-callable). Brand names are products. Never affirm a presumption with yes/haan; state the actual values separately."""


# Kept outside the pinned KB message and independent of the caller's actual
# verification, choices, balances and cancellation events.
FOLLOWUPS = """
Follow-up examples (personal reads, never not_in_kb). Control handles proof and confirmation.
After a verified account read, "Its type?" → account.type, "उसी खाते से आखिरी कटौती?" → account.last_debit, "Usi ka latest transaction?" → account.latest_transaction.
After a cancelled debit change, "Is online shopping enabled?" → card.ecom, "उस कार्ड से एटीएम चल रहा है?" → card.atm, "Ab shop pe swipe chalega?" → card.pos.
Cancellation voids the change. Never repeat it. A status check is not an action. If the target is unclear, clarify once.
"""
