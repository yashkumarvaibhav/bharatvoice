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
