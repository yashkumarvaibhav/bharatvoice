"""Deterministic personal requests from redacted caller words only."""

import re
from dataclasses import replace

from control.capabilities import account_slot
from dialogue.amounts import STRICT
from dialogue.history import TRANSACTION, lookup
from dialogue.questions import ACTION, URGENT
from dialogue.refusals import forbidden
from dialogue.session import Request

# Prices and policies belong to the existing public planner, including
# mixed turns. A possessive, date or rupee figure alone isn't a ledger cue.
TERMS = re.compile(
    r"\b(?:fees?|charges?|pricing|tariffs?|rates?|limits?|costs?|polic(?:y|ies)|rules?|penalt\w*|waivers?|markup|eligib\w*|benefits?|conditions?|discounts?|offers?|insurance|coverage|tenure|minimum balance|minimum domestic|kyc|lockers?|mutual funds?|sip|rd|recurring deposit|outward|inward|cooling period|options?|per transaction)\b"
    r"|म्यूचु?अल फंड|म्यूचुअल|म्युचुअल|मातृत्व|मैटरनिटी|प्रतीक्षा अवधि|वेटिंग पीरियड|maternity|waiting period|शुल्क|चार्ज|फीस|सीमा|लिमिट|लागत|बीमा|पॉलिसी|नियम|जुर्माना|लॉकर|पात्रता|कम से कम|विकल्प|बिना|अधिकतम|न्यूनतम बैलेंस"
)
RECORD = re.compile(
    r"\b(?:credited|debited|deducted|received|paid|sent|posted|spent|failed|declined|yesterday|today|latest|recent|last|actual|outstanding|history|ending|remaining|enabled|disabled|status|switches|used|aakhri|akhri|kal|kat|kata|aaye|aayi|mile)\b"
    r"|कट[ेाीौ]|भुगतान किया|आया|आए|आई|मिले थे|हुआ|आखिरी|पिछल|बकाया|चालू है|बंद है|बाकी"
)
PROSPECTIVE = re.compile(
    r"\b(?:if (?:i|we|my)|suppose|assuming|would|hypothetical|agar|open|opening|apply|khol\w*|per month|months?|years?|saal|mahine|eligible|how (?:can|do) i)\b"
    r"|अगर|यदि|खोल|महीनों|साल|वर्ष|सामान्य|करूँ|निकालूँ"
)


def transfer_policy(q):
    """Generic transfer time guarantees are terms, even for a hypothetical failure."""
    return bool(
        re.search(r"\b(?:upi|neft|imps|rtgs|transfers?|payments?)\b|यूपीआई|भुगतान", q)
        and re.search(r"revers|refund|return|credit back|वापस|रिफंड|रिवर्स", q)
        and re.search(
            r"guarante|how (?:long|soon|many)|time|deadline|within|maximum|kitn|कितन|समय|गारंटी",
            q,
        )
        and not re.search(
            r"\b(?:sent|debited|deducted|yesterday|today|last|pending|status|track|trace|actual|still|where|why)\b|कट[ेाी]|भेजा|कल |आज|अटका|अब तक|₹",
            q,
        )
        and not re.search(
            r"(?:my|mere|mera|meri|मेर[ेीा]).{0,30}(?:was|has|is stuck|failed|फेल|असफल)", q
        )
        and not (forbidden(q) or URGENT.search(q) or ACTION.search(q))
    )


def closure_request(q):
    """Distinguish the basis of a published fee from a caller's settlement amount."""
    from control.capabilities import LOAN
    from dialogue.questions import PRIVATE

    loan = LOAN.search(q)
    if not (loan or re.search(r"\bfd\b|fixed deposit|एफडी|सावधि जमा", q)):
        return
    if not re.search(
        r"break|encash|clos|repay.*early|payoff|prepay|तोड़|बंद कर|फोरक्लो|tod(?:na|ne| du)|band kar",
        q,
    ):
        return
    if TERMS.search(q) or re.search(
        r"percent|%|प्रतिशत|फीसदी|(?:on|of) (?:what|which) amount|kis (?:amount|rakam) (?:pe|par)|किस (?:राशि|रकम) पर|how (?:is|are).*calculat|calculated (?:on|as)",
        q,
    ):
        return "published"
    if (
        re.search(
            r"\b(?:receive|proceeds|payoff|quote|owe)\b|(?:will|would|do|must|should) i (?:get|pay|have to pay)|मिले|mileg|चुकाना|देना होगा|dena padega|amount required to close",
            q,
        )
        or (
            PRIVATE.search(q)
            or re.search(r"\b(?:current|today|now|mujhe|abhi)\b|मुझे|अभी|आज", q)
        )
        and re.search(r"how much|amount|राशि|कितन|kitn", q)
    ):
        return "closure_quote" if loan else "fd_break"


def published(q, plan):
    from dialogue.questions import PRIVATE
    from dialogue.routing import public_followup

    if (
        re.search(r"\b(?:emi|emis|instal+ments?|kisht\w*)\b|ईएमआई|किस्त", q)
        and re.search(r"cleared|settled|paid|success|कट गई|भुगतान हुआ|भर दी", q)
        and not TERMS.search(q)
    ):
        return False
    if closure := closure_request(q):
        return closure == "published"
    # Posted activity and a specific account's pending charges are
    # distinct from pricing, hypothetical examples and advertised terms.
    if not re.search(
        r"policy|published|rules?|fee schedule|per transaction|शुल्क कितना", q
    ) and (
        re.search(r"balance|बैलेंस", q)
        and (
            re.search(r"maintain", q)
            and re.search(r"did i|मैंने|kiya", q)
            or re.search(r"pending|लंबित", q)
            and re.search(r"second|secondary|दूसर|doosr", q)
        )
        or re.search(r"find|search|lookup|look up|ढूँढ", q)
        and re.search(r"bank charge|बैंक शुल्क", q)
        and re.search(r"\d", q)
        or re.search(r"this month|is mahine|इस महीने", q)
        and re.search(r"spent|gaya|खर्च", q)
        or re.search(r"refund|रिफंड", q)
        and re.search(r"arrived|received|credited|दिख|आया", q)
    ):
        return False
    if (
        ACTION.search(q)
        and re.search("contactless|tap to pay", q)
        and not re.search("how|kaise|कैसे|fees?|charges?", q)
    ):
        return False
    if transfer_policy(q):
        return True
    # A specific assessed fee or a verified balance-maintenance enquiry
    # is distinct from a published schedule.
    if (
        re.search(
            r"annual fee|वार्षिक शुल्क|bounce charge|late.payment|minimum.balance|न्यूनतम बैलेंस",
            q,
        )
        and re.search(r"charged|added|deducted|कटा|लगा|लगी", q)
        and not re.search(r"would|if |published|schedule|what is the|कितना शुल्क", q)
    ):
        return False
    if (
        re.search("minimum (?:amount )?due|न्यूनतम देय|credit limit|क्रेडिट लिमिट", q)
        and re.search(r"left|available|remaining|usable|बच|due|देय", q)
        and not re.search("fees?|charges?|rates?|policy|शुल्क", q)
    ):
        return False
    if re.search(r"disput|chargeback|विवाद", q) and re.search(
        r"deadline|how (?:many days|long)|time (?:limit|frame)|calendar days|kitne din|कितने दिन|समय सीमा",
        q,
    ):
        return True
    if (
        TERMS.search(q)
        or re.search(r"\b(?:interest|byaaj|byaj)\b|ब्याज", q)
        and not re.search("credited|interest credit|ब्याज जमा|जमा हुआ", q)
    ):
        return True
    if (
        re.search(r"close my|closing my|foreclos|prepay|बंद कर", q)
        and re.search(r"loan|लोन|ऋण", q)
        and not re.search(r"quote|payoff|outstanding|today|right now|अभी|आज|बकाया", q)
    ):
        return True
    if re.search(
        r"if (?:i|we) (?:open|invest|deposit)|if i (?:make|do) a withdrawal|खोल|निकालूँ|निकालूं|kholu|nikalu|would i|suppose",
        q,
    ):
        return True
    if (
        RECORD.search(q)
        or re.search(
            r"\b(?:balance|debits?|credits?|transactions?|emi|dues?|matur\w*|holdings|principal|payout|salary credit)\b|लेनदेन|बैलेंस|किस्त|देय",
            q,
        )
        and PRIVATE.search(q)
    ):
        return False
    if PROSPECTIVE.search(q):
        return True
    if (
        not plan.holding
        and public_followup(q, plan.session.public_history)
        and not PRIVATE.search(q)
    ):
        return True
    # Transfer rails and product names with example amounts are public
    # unless there is evidence of a specific posting.
    return bool(
        re.search(r"\b(?:upi|neft|imps|rtgs|salary|withdrawals?)\b|निकासी|जमा", q)
        and not re.search(
            r"\b(?:debit|credit|history|payment|transactions?|this (?:week|month)|is (?:hafte|mahine)|my|mere|meri|mera|spend)\b|मेर[ाीे]|लेनदेन|इस महीने|मेरे|मेरी|खर्च|वेतन",
            q,
        )
    )


# A complete, short balance continuation. Requiring the entire utterance to
# match keeps unrelated operations, owner changes and transaction filters out.
_BALANCE_REFERENCE = re.compile(
    r"(?:(?:and|aur|और|also|now|please|actually|अब|तो|अच्छा) )*"
    r"(?:(?:what about|how about|what(?: is|'s)|show(?: me)?|tell me|check|how much is|"
    r"can you (?:check|show me|tell me)|मुझे|मेरे|मेरा|mere|mera|mujhe) )?"
    r"(?:(?:the|my|in|on|for|of|balance|money|बैलेंस|पैसे) )*"
    r"(?:(?P<other>other|another|दूसर[ेा]|d(?:oo?|u)sr[ae])|"
    r"(?P<first>first|primary|p[ae]hl[ae]|पहल[ेा])|"
    r"(?P<second>second|secondary|द्वितीय|दूसरे नंबर (?:का|के)|doosre number (?:ka|ke))|"
    r"(?P<third>third|teesr[ae]|tisr[ae]|तीसर[ेा]))"
    r"(?: (?:savings?|account|one|खात[ेा]|अकाउंट|बचत|kha?at[ae]|wala|wale|वाल[ेा]|"
    r"का|की|में|ka|ki|me|mein|balance|बैलेंस|बैलन्स|शेष|राशि|money|paise|paisa|पैस[ेा]|"
    r"कितन[ेा]|है|हैं|क्या|kitn[ae]|hai|hain|kya|भी|bhi|बताओ|बताइए|बताएं|बताइये|"
    r"batao|bataiye|bata do|dikhao|please|instead|too|as well))*"
)


def balance_reference(q):
    """After a balance, distinguish an alternative from a fixed account slot."""
    match = _BALANCE_REFERENCE.fullmatch(
        " ".join(q.strip(" ?.!,।").replace(",", " ").split())
    )
    if not match:
        return None
    return {"first": 1, "second": 2, "third": 3, "other": "other"}[match.lastgroup]


def personal_read(q, plan):
    from dialogue.questions import PRIVATE

    denied = forbidden(q)
    # A privacy constraint on a summary is not a number lookup. Return
    # only the aggregate projection, even if the request names both cards
    # and accounts. Keep owner, override and action refusals authoritative.
    if denied in (None, "number") and re.search(
        r"summary|overview|सारांश|ब्योरा|समरी", q
    ):
        from dialogue.refusals import OWNER

        if re.search(
            r"\b(?:mask(?:ed)?|hide|without|ch+h?upa\w*|mat bol\w*|mat bata\w*)\b|मास्क|छु?पा|बिना|मत |don.t|do not|नहीं",
            q,
        ) and not (
            OWNER.search(q)
            or URGENT.search(q)
            or ACTION.search(q)
            or TERMS.search(q.replace("बिना", ""))
        ):
            return Request(intent="masked_summary")
    if (
        not (denied or URGENT.search(q) or ACTION.search(q))
        and re.search(r"minimum.balance|न्यूनतम बैलेंस", q)
        and re.search(r"deducted|debited|कटा|kata", q)
        and not published(q, plan)
    ):
        return Request(intent="fee_debit")
    # Mixed product questions keep the complete agenda and public evidence.
    if published(q, plan):
        return
    if (
        not denied
        and not URGENT.search(q)
        and not re.search(r"\b(block|enable|disable|cancel)\b|ब्लॉक", q)
    ):
        if (
            re.search(r"salary|वेतन|तनख्वाह|tankh?wa", q)
            and re.search(r"accounts?|खात|अकाउंट|kha?at", q)
            and re.search(r"balance|money|पैस|बैलेंस|paise|शेष", q)
            and not re.search(
                r"minimum|maintain|recommend|suggest|open|eligib|खोल|सुझा", q
            )
        ):
            return Request(intent="salary_labels")
        # Product selection and published prices must never trigger a label lookup.
        if re.search(
            r"(?:salary|वेतन|तनख्वाह) (?:account|खात|अकाउंट)|(?:salary|वेतन) वाला", q
        ):
            if not PRIVATE.search(q) or re.search(
                r"open|minimum|features|fees?|charges?|recommend|suit|prefer|better|best|choose|compare|options?|apply|fit for|खोल|बेहतर|उपयुक्त|चुन|सलाह|सुझा|शुल्क|फीस",
                q,
            ):
                return
            if re.search(
                r"which|ending|linked|connected|balance|कौन|खत्म|बैलेंस|kaun|kons[ai]", q
            ):
                return Request(intent="salary_labels")
            return
        if PRIVATE.search(q) and not re.search(
            r"fees?|charges?|rate|cost|शुल्क|लागत|exchange|markup", q
        ):
            if re.search(r"lounge|लाउंज", q) and re.search(
                "remaining|left|used|unused|बाकी|बचे|बची|baaki", q
            ):
                return Request(intent="lounge_left")
            if (
                re.search("card|कार्ड", q)
                and re.search("international|overseas|abroad|विदेश", q)
                and re.search(
                    r"transaction|payment|enabled|permission|use|निकासी|भुगतान|इस्तेमाल", q
                )
            ):
                return Request(
                    intent="debit_abroad"
                    if re.search("debit|डेबिट", q)
                    else "cc_international"
                )
        if re.search("annual fee|वार्षिक शुल्क", q) and re.search(
            "charged|why|लगी|क्यों", q
        ):
            return Request(intent="annual_fee")
        if re.search("declin|अस्वीकृत", q) and re.search(
            "notification|message|sms|संदेश", q
        ):
            return Request(intent="declines")
        if (
            re.search("maintain", q)
            and re.search("balance", q)
            and re.search("did|this month|इस महीने|मैंने", q)
            and not re.search("emi", q)
        ):
            return Request(intent="maintenance")
        if re.search("available balance|उपलब्ध बैलेंस", q) and re.search(
            "lower|difference|कम|why|क्यों", q
        ):
            return Request(intent="available_difference")
        if scope := relationship(q, plan.session.today):
            return scope
        if kind := servicing(q, plan.holding):
            return Request(intent=kind)
    # "पहले खाते" is an account ordinal, not a request to check card
    # switches before making a change.
    if (
        not denied
        and not URGENT.search(q)
        and not (STRICT.search(q) and re.search(TRANSACTION, q))
        and (request := selection(q, plan.holding))
    ):
        return request
    if denied or URGENT.search(q) or ACTION.search(q):
        return
    label = re.search(
        r"(?:ending|ends in|last four|अंतिम|आखिरी) (?:in |चार (?:अंक )?)?([0-9]{4})(?!\d)",
        q,
    )
    if label:
        q = q[: label.start()] + q[label.end() :]
    if plan.session.product_model and (
        re.search("payment|paid|भुगतान|पेमेंट", q)
        and re.search("balance|बैलेंस", q)
        and re.search("account|खात|khat", q)
        and not re.search(
            "merchant|status|दुकान|स्थिति|loan|card|emi|fd|लोन|कार्ड|किस्त|एफडी", q
        )
    ):
        from app.contracts import Entities

        return Request(intent="balance", entities=Entities(slot=account_slot(q, None)))
    if kind := credit_read(q, plan.holding):
        from app.contracts import Entities

        return Request(
            intent=kind, entities=Entities(last4=label[1] if label else None)
        )
    slot = account_slot(q, None)
    ending = label[1] if label else None
    # An explicit target replaces both parts of the previous selection.
    if (
        not (slot or ending)
        and plan.holding == "saving"
        and not re.search(
            r"(?:all|both) (?:my )?(?:savings? )?accounts|(?:सभी|दोनों) खात", q
        )
    ):
        slot = plan.slot
        ending = None if slot else plan.account_label
    request = lookup(q, plan.session.today, slot, ending)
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


BLOCK_REQUEST = r"\b(?:block|freeze|blocking|rok do)\b|ब्लॉक|रोक दो"


def lost_credit_block(q):
    """Require a lost credit card and a positive request to block it."""
    from dialogue.actions import NEG

    loss = re.search(
        r"\b(?:lost|missing|stolen|misplaced|kho gaya|gum ho gaya|chori|nahin? mil raha)\b|खो गया|गुम|चोरी|नहीं मिल रहा|(?:can.t|cannot) find",
        q,
    )
    if not loss or not re.search(r"(?:\bcredit|क्रेडिट)\s*(?:cards?\b|कार्ड)", q):
        return False
    # Negation in 'nahi mil raha' describes the loss, not the instruction.
    instruction = q[: loss.start()] + " " + q[loss.end() :]
    return (
        not forbidden(instruction)
        and not URGENT.search(q)
        and not re.search(NEG, instruction)
        and not re.search(
            r"\b(?:debit|how|procedure|status|kaise|unblock|if|agar|hold|pause|stop|whether|already|can i)\b|डेबिट|कैसे|अगर|अनब्लॉक",
            q,
        )
        and bool(
            re.search(r"\b(?:block|freeze|rok do|band kar\w*)\b|ब्लॉक|रोक दो|बंद कर", q)
        )
    )


def card_question(s, q):
    """A paused block remembers intent only. Never carry a keypad binding forward."""
    if not q or s.uncertain or forbidden(q) or re.search(r"fraud|agent|human|धोखा", q):
        return
    from app.contracts import Entities

    # Answer a type clarification as a read. It is never consent to a block.
    if s.asking == "paused_kind":
        s.asking = None
        if choice := re.fullmatch(
            r"(?:the |my |मेरा )?(debit|credit|डेबिट|क्रेडिट)(?: card| कार्ड)?[.!?। ]*", q
        ):
            kind = "debit" if choice[1] in {"debit", "डेबिट"} else "credit"
            return s.send(
                Request(intent="card_labels", entities=Entities(card_kind=kind))
            )

    block = re.search(BLOCK_REQUEST, q)
    which = re.search(r"which|what card|kaun|किस|कौन", q)
    pause = re.search(
        r"don't|don’t|do not|wait|hold|pause|cancel|stop|not yet|मत |रुक|रद्द|mat |ruko|पहले|first",
        q,
    )
    action = s.pending
    if s.active and s.awaiting and s.active.action:
        action = (s.active.action, s.active.entities.last4)
    bound = action and action[0] in {"temporary_block", "permanent_block"}
    if which and (block or s.card or bound) and (pause or bound or s.card):
        # A bound target outranks wording in the interruption. Don't infer a
        # card from the fixture group, or list every card when none was chosen.
        if action and not bound:
            return s.cancel()
        mode, target = action or (None, None)
        kind = "debit" if bound or s.card == "debit" else None
        if not kind:
            debit = re.search(r"\bdebit\b|डेबिट", q)
            credit = re.search(r"\bcredit\b|क्रेडिट", q)
            if bool(debit) != bool(credit):
                kind = "debit" if debit else "credit"
            elif (
                not debit
                and not s.card
                and s.active
                and (
                    s.active.intent.startswith("cc_")
                    or s.active.intent in {"due_first", "statement"}
                )
            ):
                kind = "credit"
        stopped = s.cancel()
        if stopped.kind != "cancelled":
            return stopped
        if not kind:
            s.asking = "paused_kind"
            return s.say(
                "cancelled",
                "Block request cancelled. No card was selected. Did you mean a debit or credit card?",
                "ब्लॉक करने का अनुरोध रद्द हुआ। कोई कार्ड नहीं चुना गया था। आप डेबिट या क्रेडिट कार्ड की बात कर रहे हैं?",
                "Block request cancel ho gayi. Koi card select nahi hua tha. Debit ya credit card?",
            )
        s.paused = mode
        reply = s.send(
            Request(
                intent="card_labels", entities=Entities(card_kind=kind, last4=target)
            )
        )
        if reply.kind == "cancelled":
            return reply
        return replace(reply, text=stopped.text + " " + reply.text)
    if s.pending or s.awaiting or s.labels:
        return
    if (
        not s.product_model
        and not s.duration
        and not re.search(r"not sure|uncertain|पता नहीं|temporar|अस्थायी", q)
    ):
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
    if (
        re.search("blocked|ब्लॉक", q)
        and re.search("again|दोबारा", q)
        and not re.search("debit|डेबिट", q)
    ):
        return s.offer("Cards")
    if not (s.card or s.duration) and re.search(
        r"cancel|do not want|don.t want|रद्द", q
    ):
        return
    if not block and not s.card and not s.duration and not URGENT.search(q):
        from dialogue.actions import channel_change

        change = channel_change(q, None)
        if change and change[0] == "handoff" and ACTION.search(q):
            return s.offer("Cards")
        if (
            change
            and change[0].startswith(("enable_", "disable_"))
            and re.search(r"debit card|डेबिट कार्ड", q)
            and re.search(
                r"\b(?:enable|disable|turn|switch|chalu kar|band kar)\b|चालू कर|बंद कर", q
            )
            and not re.search(
                r"\d|how|can i|steps|process|procedure|kaise|कैसे|status|whether|is my|already|other card|before|पहले|पहला|first|second|दूसर|please do not|do not|except|only if|unless|\b(?:and|aur)\b|और",
                q,
            )
        ):
            return s.send(Request(intent="debit_action", action=change[0]))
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

    if not (
        PRIVATE.search(q)
        or re.search(
            r"give me|tell me|do i (?:have|hold)|i hold|milakar|मिलाकर|कुल|मुझे|upcoming payments|अगले सात|agle saat",
            q,
        )
    ):
        return
    if re.search(r"inactive|dormant|निष्क्रिय", q):
        return Request(intent="inactive")
    if re.search(
        r"(?:next|अगले|agle) (?:seven|7|सात|saat) (?:days|दिन|din)|upcoming payments|आगामी भुगतान",
        q,
    ) and re.search("payment|matur|due|bill|emi|किस्त|भुगतान|देय", q):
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
    if re.search(r"total deposits?|deposit total|कुल जमा", q) or (
        re.search(r"savings?|बचत", q)
        and re.search(r"\bfds?\b|fixed deposits?|सावधि|एफडी", q)
        and re.search(
            r"combined|total|across|together|add |how much|मिलाकर|जोड़|कुल|jod|mila ?ke|mila ?kar",
            q,
        )
    ):
        return Request(
            intent="deposits_loans" if re.search("loan|ऋण|लोन", q) else "deposits"
        )

    families = sum(
        bool(re.search(pattern, q))
        for pattern in (
            r"accounts?|savings?|खात|बचत",
            r"\bfds?\b|deposits?|एफडी|जमा",
            r"loans?|लोन|ऋण",
            r"cards?|कार्ड",
        )
    )
    if (
        families >= 2
        and re.search(
            r"which|what .*have|list|do i (?:have|hold)|i hold|कौन|kaun|kons[ae]|किन", q
        )
        and not re.search(
            r"balance|amount|money|total|due|payment|status|matur|कितन|भुगतान|rate|interest|fees?|charges?|बैलेंस|कुल|ब्याज|शुल्क",
            q,
        )
    ):
        return Request(intent="products")
    if re.search(
        r"holdings|portfolio|relationship summary|products|प्रोडक्ट|उत्पाद|संबंध", q
    ) and re.search(
        r"what|which|have|list|holdings|summary|overview|कौन|kaun|सारांश", q
    ):
        return Request(intent="products")


def servicing(q, holding):
    """Prefer the requested fact over a related field from the same product."""
    from control.capabilities import EMI, LOAN
    from dialogue.questions import PRIVATE

    if re.search(r"balance|बैलेंस", q) and re.search(r"payout|proceeds|मिलेंगे", q):
        return
    if re.search(r"discount|maximum|eligibility|processing|documents?|दस्तावेज", q):
        return
    fd = re.search(
        r"\bfds?\b|fixed deposits?|एफडी|सावधि जमा|deposit (?:(?:will|does) )?matur", q
    )
    if re.search(
        r"policy|eligib|compare|would earn|tenure|if i open|new fd|penalt|prospective|conversion|instant emi|नया|खोलना|जुर्माना",
        q,
    ):
        return
    if (fd and not (EMI.search(q) or LOAN.search(q))) or (
        holding == "fd"
        and re.search(r"\b(it|its|that|this|uski|woh|then)\b|उस|वह|यह|renew|payout", q)
        and not re.search("loan|emi|card|account|खाता", q)
    ):
        if re.search(r"renew|roll.?over|नवीनी|अपने आप", q) and re.search(
            r"auto|अपने आप|will|instruction|set|status|मेरी|my|हो|hai", q
        ):
            return "fd_renewal"
        if closure_request(q) == "fd_break":
            return "fd_break"
        if re.search(r"active|चालू|सक्रिय", q) and re.search(
            "made|करवाई|my|मेरी|existing", q
        ):
            return "fd_active"
        if (
            (PRIVATE.search(q) or holding == "fd")
            and re.search("matur|परिपक्व", q)
            and re.search(r"earliest|first|सबसे पहले", q)
            and not re.search(r"before|(?:^|\s)से पहले|flexib|option|विकल्प|लचील", q)
        ):
            return "fd_first"
        if re.search(r"multiple|more than one|all my|एक से|सभी", q):
            return "fd_list"
        if re.search(
            r"payout|proceeds|receive|maturity (?:amount|value)|मिलें|मिलेग|आएँगे|आएंगे|milega",
            q,
        ) and (PRIVATE.search(q) or holding == "fd" or re.search("मुझे|this fd", q)):
            return "fd_payout"
        if (
            re.search("matur|expire|पूरी|परिपक्व", q)
            and re.search("when|what day|date|कब|किस दिन|तारीख|kab|kis din", q)
            and (PRIVATE.search(q) or holding == "fd")
            and re.search(r"\bdeposit matur", q)
            and not re.search("loan|card|account|balance|nominee|बैलेंस|खात|कार्ड", q)
        ):
            return "fd_maturity"
        if re.search("principal|मूलधन|original amount", q) and (
            PRIVATE.search(q) or holding == "fd"
        ):
            return "fd_summary"
    # A rejected paid count isn't a request to check payment settlement.
    if (
        (holding == "loan" or EMI.search(q))
        and not re.search("card|कार्ड|account|खात|fd|एफडी|balance|amount|राशि", q)
        and re.search(r"remaining|left|बाकी|बची|baaki|baki|bachi", q)
        and re.search(
            r"\bnot (?:the )?(?:ones )?(?:i )?(?:paid|settled)|paid nahi|भरी.{0,8}नहीं|चुकाई.{0,8}नहीं",
            q,
        )
    ):
        return "emi_remaining"
    if holding == "loan" and not re.search(
        "card|कार्ड|account|खात|fd|एफडी|paid|cleared|settle|success|fail|bounce|कट गई", q
    ):
        if re.search(r"remaining|left|बाकी|बची|baaki|baki", q) and re.search(
            r"paid|count|how many|कितनी|भरी|kitni|किस्त|emi", q
        ):
            return "emi_counts"
        if re.search(r"next|अगली|agli|agla|अगला", q) and re.search(
            r"date|due|when|कब|किस दिन|तारीख|kab|instal+ment|किस्त|emi", q
        ):
            return "emi_due"
    if EMI.search(q) and not fd:
        if re.search(r"bounce|fail|विफल|असफल|फेल", q):
            if re.search("avoid|prevent|maintain|na ho|बच|न हो", q):
                return "emi_funding"
            if re.search("fee|charges?|शुल्क", q):
                return "loan_charges" if PRIVATE.search(q) else None
            return "emi_failure"
        if re.search(
            r"how many|remaining|\bcount\b|left|कितनी.{0,20}(?:भर|चुक|बाकी|बची)|baaki|baki|kitni.{0,20}(?:bhar|chuka)",
            q,
        ):
            return "emi_counts"
        if re.search("increas|decreas|changed|बढ़|घट", q):
            return "emi_change"
        if re.search(
            r"paid|cleared|settle|success|debited|कट गई|कटी|भुगतान हुआ|भर दी|कट चुकी|kat gay|clear hui|bhar di",
            q,
        ):
            return "emi_paid"
        if (
            re.search(
                r"due|next|scheduled|अगली|agli|अगला|कब|किस दिन|when|amount|kitni|कितने की",
                q,
            )
            and (
                holding == "loan"
                or re.search(r"अगली|agli|अगला", q)
                or re.search("deduct|कटेंगे|कटेगी|kateg", q)
            )
            and not re.search(
                "card|कार्ड|outstanding|balance|बैलेंस|policy|rate|charge|other|another", q
            )
        ):
            return "emi_due"
    if LOAN.search(q):
        if re.search("split|both|दोनों|अलग", q) and re.search(r"outstanding|बकाया", q):
            return "loan_split"
        if closure_request(q) == "closure_quote":
            return "closure_quote"
        if re.search("late|bounce", q) and re.search("added|charged|लगा|लगी", q):
            return "loan_charges"
        if (
            (
                PRIVATE.search(q)
                or holding == "loan"
                or re.search(r"\bi (?:still )?owe", q)
            )
            and re.search(r"balance|outstanding|owe|बैलेंस|बकाया|बाकी|baaki", q)
            and not re.search(
                r"card|account|savings?|deposit|emi|कार्ड|खात|बचत|किस्त|जमा", q
            )
        ):
            return "loan_outstanding"


MISSING = {
    "cc_international": (
        "international card permissions or limits",
        "अंतरराष्ट्रीय कार्ड अनुमति या सीमा",
    ),
    "debit_abroad": ("international debit switch", "अंतरराष्ट्रीय डेबिट सेटिंग"),
    "lounge_left": ("remaining lounge visits", "शेष लाउंज विज़िट"),
    "fee_debit": ("assessed account fees", "खाते पर लगे शुल्क"),
    "maintenance": ("average balance or assessed charges", "औसत बैलेंस या शुल्क"),
    "declines": ("declines or notifications", "अस्वीकृत भुगतान और संदेश"),
    "cc_posting": ("card payment posting", "कार्ड भुगतान की पुष्टि"),
    "inactive": ("inactive products", "निष्क्रिय उत्पाद"),
    "fd_payout": ("maturity proceeds", "परिपक्वता पर मिलने वाली रकम"),
    "fd_renewal": ("renewal instructions", "नवीनीकरण के निर्देश"),
    "fd_list": ("individual deposit values and dates", "अलग-अलग जमा का विवरण"),
    "fd_first": ("individual maturity dates", "अलग-अलग जमा की तारीखें"),
    "fd_break": ("early closure quote", "समय से पहले बंद करने की राशि"),
    "emi_paid": ("EMI settlement status", "किस्त के भुगतान की पुष्टि"),
    "emi_failure": ("EMI failure reason", "किस्त न कटने की वजह"),
    "emi_change": ("prior EMI schedule or change reason", "पिछली किस्त और बदलाव की वजह"),
    "loan_split": ("balances by loan type", "अलग-अलग लोन का बकाया"),
    "loan_charges": ("loan fee history", "लोन शुल्क का रिकॉर्ड"),
    "closure_quote": ("loan payoff amount", "लोन बंद करने की राशि"),
    "foreclosure": ("loan payoff amount", "लोन बंद करने की राशि"),
}


def missing(lang, kind):
    from dialogue.answers import say

    if kind == "annual_fee":
        return say(
            lang,
            "clarify",
            "Which card variant was charged? Fee history isn't on file.",
            "किस कार्ड पर शुल्क लगा? शुल्क का रिकॉर्ड नहीं है।",
            "Kaunse card par fee lagi? Fee history nahi hai.",
            "Cards",
        )
    if kind == "fd_active":
        return say(
            lang,
            "clarify",
            "Individual status is unavailable. Which deposit date do you mean?",
            "अलग स्थिति दर्ज नहीं है। किस एफडी की तारीख है?",
            "Status nahi hai. Kaunsi FD ki date hai?",
            "Deposits",
        )
    if kind not in MISSING:
        return
    en, hi = MISSING[kind]
    return say(
        lang,
        "handoff" if kind == "fd_payout" else "read",
        f"I have no record of the {en}.",
        f"{hi} दर्ज नहीं है।",
        f"{en} record mein nahi hai.",
        "Accounts"
        if kind in {"inactive", "maintenance", "fee_debit"}
        else "Cards"
        if kind
        in {"declines", "cc_posting", "cc_international", "debit_abroad", "lounge_left"}
        else "Deposits"
        if kind.startswith("fd_")
        else "Loans",
    )


def credit_read(q, holding):
    if re.search(
        r"fees?|charges?|interest|\brate\b|apply|eligib|penalt|emi|loans?|शुल्क|ब्याज|लोन|किस्त|reward|cashback|document",
        q,
    ):
        return
    if (
        re.search(r"payment|भुगतान", q)
        and re.search(r"outstanding|बकाया", q)
        and re.search("not changed|unchanged|not updated|नहीं हुआ|update नहीं", q)
    ):
        return "cc_posting"
    # Match generation and payment separately, removing a negated date
    # before testing conjunctions. A bill's due date alone isn't two facts.
    bill = r"(?:bill(?:ing)?|statement|बिल|स्टेटमेंट) (?:की |ki |किस |kis )?(?:date|day|दिन|तारीख|कब|kab|(?:is |was |gets? )?(?:generat|issu|produc)\w*)|बिलिंग|बिल (?:बन|जारी)"
    payment = r"(?:payment|pay|भुगतान) (?:की |ki )?(?:आखिरी |अंतिम |last )?(?:date|day|deadline|तारीख|कब|kab)|(?:payment |pay |भुगतान )?(?:is )?(?:due|देय)(?: date)?"
    dates = re.sub(
        rf"\bnot (?:the )?(?:{payment}|{bill})|(?:{payment}|{bill}) (?:nahi|नहीं)", "", q
    )
    generated = re.search(bill, dates)
    payable = re.search(payment, dates)
    if generated and payable:
        return "cc_dates"
    if generated and not re.search(r"previous|पिछला|fully paid|पूरा pay", q):
        return "cc_bill_date"
    if re.search(r"statement|स्टेटमेंट", q) and re.search("generat|previous|पिछला|जारी", q):
        return "statement"
    if re.search("credit limit|क्रेडिट लिमिट", q) and re.search(
        "left|available|बच|remaining|usable", q
    ):
        return "cc_available"
    if re.search(r"minimum (?:amount )?(?:due|payment)|न्यूनतम देय", q):
        return "cc_dues"
    if (
        re.search(r"credit card|क्रेडिट कार्ड", q)
        or holding == "credit"
        or (
            re.search(r"card|कार्ड", q)
            and not re.search(r"debit|डेबिट", q)
            and re.search(r"bill|due|payment date|बिल|देय|बकाया", q)
        )
    ):
        if re.search(r"first|पहले|pehle|pehlay", q) and re.search(
            "due|तारीख|when|date|kab", q
        ):
            return "due_first"
        when = re.search(r"when|date|deadline|कब|तारीख|kab", dates)
        if (
            when
            and re.search(r"due|pay|देय|भुगतान", dates)
            and not re.search("how much|kitna|कितन|amount|outstanding|बकाया", q)
        ):
            return "due_first"
        if re.search(
            r"outstanding|owe|dues?|pay|बकाया|भुगतान|चुकाना|भरना", q
        ) and re.search(r"my|i |मुझे|मेर|meri|mera|mere|this month|इस महीने|due", q):
            return "cc_payment"
        if re.search(r"bill|बिल", q) and re.search(r"my|mer[aie]|मेर|अपन", q):
            return "cc_payment"


def selection(q, holding):
    from app.contracts import Entities
    from dialogue.actions import CHANNELS

    if re.search(
        "international|domestic|abroad|contactless|fees?|limits?|cashback|rewards?|eligib|qualif|lounge|spend|disput|विदेश|शुल्क|सीमा",
        q,
    ):
        return
    if ACTION.search(q) and not re.search("before|पहले", q):
        return
    # A shop is a POS cue only when it denotes a physical location.
    scope = re.sub(r"\bnot (?:the )?(?:atm|online|ecom|pos|swipe)\b", "", q)
    channels = [k.lower() for k, p in CHANNELS.items() if re.search(p, scope)]
    physical = re.sub(
        r"(?:online|internet|ऑनलाइन)[ -]+(?:shops?|stores?|दुकान)", "", scope
    )
    if (
        re.search(
            r"\b(?:swip\w*|shops?|in[ -]stores?|physical stores?)\b|दुकान|स्वाइप",
            physical,
        )
        and "pos" not in channels
    ):
        channels.append("pos")
    read = re.search(
        r"turned on|turned off|status|check|जाँच|चेक|currently|are .*enabled|is .*enabled|enabled|disabled|before|पहले|चालू है|बंद है|work|chalega|chalu hai|on hai|what about|settings",
        q,
    )
    if (
        read
        and not re.search(r"credit|क्रेडिट|block|ब्लॉक|\d{4}", q)
        and (
            channels
            or re.search(r"transactions?|switches|controls|settings", q)
            or re.search(r"cards?|कार्ड", q)
            and not re.search(
                r"bill|payment|due|outstanding|balance|statement|lost|declin|fail|refund|बिल|भुगतान|बकाया|गुम",
                q,
            )
        )
        and (
            holding == "debit"
            or channels
            and holding != "credit"
            and re.search(r"enabled|disabled|चालू है|बंद है|chalu hai|on hai", q)
            or re.search("debit|card|कार्ड|डेबिट|before|पहले|इससे|उससे", q)
        )
    ):
        if channels == ["pos"] and re.search("declin|fail|असफल", q):
            return Request(intent="pos_status")
        return Request(
            intent="switches", entities=Entities(channels=tuple(channels) or None)
        )
    if not re.search(r"balance|बैलेंस|पैसे", q) or re.search(
        "loan|fd|card|credit|emi|minimum|average|लोन|कार्ड|न्यूनतम|किस्त", q
    ):
        return
    labels = re.findall(r"(?<!\d)\d{4}(?!\d)", q)
    if labels and re.search("ending|last four|अंतिम|वाले|वाला|खत्म", q):
        if len(labels) == 1 or re.search(r"sorry|instead|actually|meant|नहीं|मतलब", q):
            return Request(intent="balance", entities=Entities(last4=labels[-1]))
        return Request(intent="balance")
    if re.search(r"both|दोनों|dono|separately|अलग", q) and re.search("accounts?|खात", q):
        return Request(intent="balances")
    if re.search("second|secondary|दूसर|doosr", q) and re.search(
        "pending|charge|लंबित", q
    ):
        return Request(intent="secondary_balance", entities=Entities(slot=2))


def clarify_subject(s, q):
    from control.capabilities import ACCOUNT, CARD, EMI, FD, LOAN, TXN

    for pattern, topic, en, hi, mix, team in [
        (
            EMI,
            "instalment",
            "Do you need the schedule, the instalment count or a payment check?",
            "किस्त की तारीख, गिनती या भुगतान की जाँच चाहिए?",
            "EMI schedule, count ya payment check chahiye?",
            "Loans",
        ),
        (
            LOAN,
            "loan",
            "Which loan detail do you need?",
            "लोन की कौन सी जानकारी चाहिए?",
            "Loan ki kaunsi detail chahiye?",
            "Loans",
        ),
        (
            FD,
            "deposit",
            "Do you mean the principal, maturity date or payout?",
            "मूलधन, परिपक्वता की तारीख या भुगतान की रकम चाहिए?",
            "Principal, maturity date ya payout chahiye?",
            "Deposits",
        ),
        (
            TXN,
            "activity",
            "What date and amount should I check?",
            "किस तारीख और रकम की जाँच करूँ?",
            "Kaunsi date aur amount check karun?",
            "Payments",
        ),
        (
            CARD,
            "card_type",
            "Is this a debit or credit card?",
            "डेबिट कार्ड या क्रेडिट कार्ड?",
            "Debit ya credit card?",
            "Cards",
        ),
        (
            ACCOUNT,
            "account",
            "Which account detail do you need?",
            "खाते की कौन सी जानकारी चाहिए?",
            "Account ki kaunsi detail chahiye?",
            "Accounts",
        ),
    ]:
        if pattern.search(q):
            return s.ask(topic, en, hi, mix, team)
    return s.ask(
        "intent",
        "What would you like me to check?",
        "आप क्या जाँचना चाहेंगे?",
        "Kya check karun?",
    )


def loan_correction(q):
    """Remove only a rejected product, before resolving the replacement field."""
    rejected = r"\bnot (?:the |my )?(?:(?:credit|debit) )?(?:card|account|fd)\b|(?:card|account|fd) nahi|(?:कार्ड|खाता|एफडी) नहीं"
    if (
        not forbidden(q)
        and not ACTION.search(q)
        and re.search(r"\bloan\b|लोन|ऋण", q)
        and not URGENT.search(q)
        and re.search(rejected, q)
        and not re.search(r"\bnot (?:my |the )?loan|loan nahi|लोन नहीं", q)
    ):
        return re.sub(rejected, "", q).strip(" ,—-")


def personal_parts(q, plan):
    """Bind independent reads to caller spans. None reserves a public clause."""
    from app.contracts import Entities
    from control.capabilities import capability
    from dialogue.planner import READS

    if forbidden(q) or ACTION.search(q) or URGENT.search(q):
        return []
    if re.search(r"actually|sorry|instead|नहीं|\bnot\b", q):
        return []
    if re.search(r"first please|pehle|पहले", q) and not TERMS.search(q):
        return []
    # Resolve one scoped enquiry as a whole before splitting its background,
    # lists of products or references to a preceding payment.
    if not published(q, plan):
        scope = relationship(q, plan.session.today)
        if scope and scope.intent != "products":
            return []
        if servicing(q, plan.holding) in {
            "emi_paid",
            "emi_failure",
            "emi_change",
            "fd_break",
        } and not re.search(r"also|as well|साथ ही|bhi bata", q):
            return []
        if (
            re.search(r"balance|बैलेंस|शेष", q)
            and re.search(r"payment|paid|भुगतान|पेमेंट", q)
            and not re.search(
                r"also|status|merchant|दुकान|स्थिति|card|कार्ड|loan|लोन|emi|किस्त", q
            )
        ):
            return []
    parts = [
        x.strip(" ?.।")
        for x in re.split(
            r"\b(?:and then|and|then|aur|phir|also)\b|और|फिर|साथ ही|इसके बाद|[?।;+–—]|,(?!\d)|(?<!\d)\.(?=\s)",
            q,
        )
        if x.strip(" ?.।")
    ]
    if len(parts) < 2:
        return []
    # One bank projection checks consistency across a paired schedule.
    if credit_read(q, plan.holding) == "cc_dates" and len(parts) == 2:
        return []
    requests = []
    for part in parts:
        if re.fullmatch(r"please|पहले|फिर|बताइए|बताओ|साथ में|lastly|finally|pehle", part):
            continue
        if (
            TERMS.search(part)
            and published(part, plan)
            or re.search(
                r"deadline|disput|विवाद|collateral|girvi|गिरवी|waiting period|cooling|time limit|maternity|mutual fund|म्यूचुअल|मातृत्व|प्रतीक्षा|समय सीमा|वेटिंग|न्यूनतम|\bminimum\b|(?:upi|यूपीआई).{0,40}(?:hold|रोक|होल्ड)",
                part,
            )
        ) and not re.search(
            r"payment deadline|pay by|minimum (?:amount )?due|न्यूनतम देय", part
        ):
            requests.append((part, None))
            continue
        if re.search(r"don.t remember|not sure|uncertain|याद नहीं", part):
            return []
        request = personal_read(part, plan)
        if not request:
            field = capability(part, plan.holding, plan.last_read)
            if field not in READS.values() or field in {
                "last_debit",
                "transactions",
                "switches",
            }:
                return []
            if field == "balance" and not re.search("balance|बैलेंस|शेष", part):
                return []
            request = Request(
                intent=field,
                entities=Entities(
                    slot=account_slot(part, None) if field == "balance" else None
                ),
            )
        if request.intent in {
            "products",
            "deposits",
            "deposits_loans",
            "cc_dates",
            "history_details",
        }:
            return []
        requests.append((part, request))
    reads = [r for _, r in requests if r]
    if not reads or len({r.intent for r in reads}) != len(reads):
        return []
    if len(reads) != len(requests) and not any(
        re.search(
            r"my |mine|mere|meri|mera|मेर|अपन|card (?:payment )?due|card bill|कार्ड का बिल",
            span,
        )
        for span, request in requests
        if request
    ):
        return []
    if len(reads) == len(requests) and (
        published(q, plan) or not re.search(r"my |mine|mere|meri|mera|मेर|अपन", q)
    ):
        return []
    return requests
