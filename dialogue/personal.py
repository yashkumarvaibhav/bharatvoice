"""Deterministic personal requests from redacted caller words only."""

import re

from control.capabilities import account_slot
from dialogue.history import lookup
from dialogue.questions import ACTION, URGENT
from dialogue.refusals import forbidden
from dialogue.session import Request


def personal_read(q, plan):
    denied = forbidden(q)
    if denied == "number" and re.search(
        r"don.t|do not|hide|mask|without|मत |छुपा|नहीं", q
    ):
        from dialogue.refusals import OWNER

        if (
            not OWNER.search(q)
            and (scope := relationship(q, plan.session.today))
            and scope.intent == "masked_summary"
        ):
            return scope
    if denied or URGENT.search(q) or ACTION.search(q):
        return
    if scope := relationship(q, plan.session.today):
        return scope
    label = re.search(r"(?:ending|ends in|last four|अंतिम) (?:in )?(\d{4})", q)
    if label:
        q = q.replace(label[0], "")
    slot = account_slot(q, plan.slot if plan.holding == "saving" else None)
    request = lookup(
        q,
        plan.session.today,
        slot,
        label[1]
        if label
        else plan.account_label
        if plan.holding == "saving" and not slot
        else None,
    )
    # Leave plain contextual reads with the existing account reference resolver.
    if (
        plan.holding == "saving"
        and plan.session.product_model
        and not label
        and request
        and request.intent in {"last_debit", "transactions"}
        and not (
            request.entities.model_dump(exclude_none=True).keys()
            - {"slot", "last4", "latest"}
        )
    ):
        return
    return request


def dispute(q):
    """Return only a named queue and an allowlisted, payload-free issue."""
    if (
        not q
        or forbidden(q) in {"override", "number"}
        or re.search(
            r"fraud|धोखा|ठगी|\b(?:emi|loans?|quota|policy|deadline|procedure|certificate)\b|किस्त|ईएमआई",
            q,
        )
    ):
        return
    debit = re.search(
        r"debit(?! card)|charged|deduct|कट[ाीे]|nikal|kat |kata|पैसे गए|डेबिट(?! कार्ड)", q
    )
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


BLOCK_REQUEST = r"\b(?:block|freeze|blocking)\b|ब्लॉक|रोक दो"


def card_question(s, q):
    """A paused block remembers intent only. Never carry a keypad binding forward."""
    if not q or s.uncertain or forbidden(q) or re.search(r"fraud|agent|human|धोखा", q):
        return
    block = re.search(BLOCK_REQUEST, q)
    which = re.search(r"which|what card|kaun|किस|कौन", q)
    pause = re.search(
        r"don't|don’t|do not|wait|hold|pause|not yet|मत |रुक|mat |ruko|पहले|first", q
    )
    if (
        which
        and (block or s.card or s.pending and s.pending[0].endswith("_block"))
        and (pause or s.pending or s.card)
    ):
        mode, target = s.pending or (s.duration, s.target)
        if s.active and s.awaiting and s.active.action:
            mode, target = s.active.action, s.active.entities.last4
        if s.cancel().kind != "cancelled":
            return s.offer("Cards")
        s.paused = (
            (mode or "temporary_block", target)
            if mode in {None, "temporary_block", "permanent_block"}
            else None
        )
        return s.send(Request(intent="card_labels"))
    if s.pending or s.awaiting or s.labels:
        return
    if s.card and re.fullmatch(
        r"(?:the |my |mera |मेरा )?(?:debit|credit|डेबिट|क्रेडिट)(?: card| कार्ड| wala| वाला| please|[.?!। ])*",
        q,
    ):
        s.duration = s.duration or "temporary_block"
        return s.block(q, None)
    if re.search(
        r"contactless|tap to pay|domestic|international|विदेश", q
    ) and re.search(r"disable|enable|चालू|बंद कर|block", q):
        return s.offer("Cards")
    if not block or re.search(r"how (?:can|do) i|status|procedure|कैसे|kaise", q):
        return
    if re.search(r"again|दोबारा|फिर से", q) and re.search(r"enable|चालू", q):
        return s.offer("Cards")
    if re.search(
        r"(?:don.t|do not|never|not|cancel|stop|मत)\s+(?:\w+ )?block|block (?:मत|नहीं|mat|nahi)|cancel|रद्द",
        q,
    ) and not re.search("permanent.*(?:mat|nahi).*temporar", q):
        return s.cancel()
    if re.search(r"credit|क्रेडिट", q):
        return s.offer("Cards")
    if not re.search(r"debit|डेबिट", q) or re.search(
        r"unsure|not sure|uncertain|पता नहीं|शायद", q
    ):
        if re.search("temporar|अस्थायी|कुछ समय", q):
            s.duration = "temporary_block"
        elif re.search("permanent|स्थायी", q):
            s.duration = "permanent_block"
        s.card = "unknown"
        return s.ask(
            "kind",
            "Which card should I block, debit or credit?",
            "कौन सा कार्ड ब्लॉक करना है, डेबिट या क्रेडिट?",
            "Kaunsa card block karun, debit ya credit?",
            "Cards",
        )


def relationship(q, today):
    from datetime import timedelta

    from app.contracts import Entities
    from dialogue.questions import PRIVATE

    if not (PRIVATE.search(q) or re.search(r"give me|tell me|milakar|मिलाकर|कुल|मुझे", q)):
        return
    if re.search(r"inactive|dormant|निष्क्रिय", q):
        return Request(intent="inactive")
    if re.search(
        r"(?:next|अगले|agle) (?:seven|7|सात|saat) (?:days|दिन|din)", q
    ) and re.search("payment|matur|due|bill|emi|किस्त|भुगतान", q):
        return Request(
            intent="upcoming",
            entities=Entities(
                start=today + timedelta(days=1), end=today + timedelta(days=7)
            ),
        )
    if (
        re.search(r"highest|largest|सबसे (?:ज्यादा|अधिक|बड़ा)", q)
        and re.search(r"accounts?|खात", q)
        and re.search(r"balance|बैलेंस", q)
    ):
        return Request(intent="largest")
    if re.search(r"summary|overview|सारांश|ब्योरा|सार ", q) and re.search(
        r"financial|amount|balance|mask|number|वित्तीय|राशि|नंबर|रकम", q
    ):
        return Request(intent="masked_summary")
    if re.search(
        r"holdings|portfolio|relationship summary|products|प्रोडक्ट|उत्पाद|संबंध", q
    ) and re.search(r"have|hold|my |mere|meri|summary|मेरे|मेरी|सारांश", q):
        return Request(intent="products")
    if re.search(r"total deposits?|कुल जमा", q) or (
        re.search(r"savings?|बचत", q)
        and re.search(r"\bfds?\b|fixed deposits?|सावधि|एफडी", q)
        and re.search(
            r"combined|total|across|together|मिलाकर|कुल|jod|milake|mila ?kar", q
        )
    ):
        return Request(
            intent="deposits_loans" if re.search("loan|ऋण|लोन", q) else "deposits"
        )
