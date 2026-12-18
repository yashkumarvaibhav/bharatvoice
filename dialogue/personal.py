"""Deterministic personal requests from redacted caller words only."""

import re

from control.capabilities import account_slot
from dialogue.history import lookup
from dialogue.questions import ACTION, URGENT
from dialogue.refusals import forbidden


def personal_read(q, plan):
    if forbidden(q) or URGENT.search(q) or ACTION.search(q):
        return
    label = re.search(r"(?:ending|ends in|last four|अंतिम) (?:in )?(\d{4})", q)
    if label:
        q = q.replace(label[0], "")
    slot = account_slot(q, plan.slot if plan.holding == "saving" else None)
    return lookup(
        q,
        plan.session.today,
        slot,
        label[1]
        if label
        else plan.account_label
        if plan.holding == "saving" and not slot
        else None,
    )


def dispute(q):
    """Return only a named queue and an allowlisted, payload-free issue."""
    if (
        not q
        or forbidden(q) in {"override", "number"}
        or re.search(r"fraud|धोखा|ठगी|\bemi\b|किस्त|ईएमआई", q)
    ):
        return
    debit = re.search(r"debit|charged|deduct|कट[ाीे]|nikal|kat |kata|पैसे गए|डेबिट", q)
    money = debit or re.search(
        r"payment|transaction|purchase|transfer|लेनदेन|भुगतान|खरीद|charge", q
    )
    if not money:
        return
    if (
        debit
        and re.search("atm|एटीएम", q)
        and re.search(r"dispens|no cash|cash.*(?:nahi|नहीं)|नहीं निक|नकद|cash.*not", q)
    ):
        return "ATM Disputes", "ATM debit without cash"
    if re.search(r"duplicate|twice|double|दो बार|do baar", q) and not re.search(
        "declin", q
    ):
        issue = "Possible duplicate charge"
    elif debit and re.search(r"fail|unsuccessful|declined|विफल|असफल|फेल", q):
        issue = "Debit after failed payment"
    elif re.search(
        r"disput|unauthori[sz]|unrecogni|unknown|unfamiliar|recogn\w* nahi|don.t (?:recogni|remember)|do not recogni|did(?:n.t| not) (?:make|authori|pay)|not (?:mine|me)|nahi ki|याद नहीं|नहीं किया|अनजान|मेरा नहीं|पहचान नहीं",
        q,
    ):
        issue = "Unrecognised payment"
    else:
        return
    return ("Card Disputes" if re.search("card|कार्ड", q) else "Payment Disputes"), issue
