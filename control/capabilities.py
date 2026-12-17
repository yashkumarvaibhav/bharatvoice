"""Cross-check proposed gaps against caller words and closed, local call context.

This module can propose an existing operation or ask for clarification. It has
no bank client, proof, confirmation binding or access to any customer result.
"""

import re

from dialogue.actions import CHANNELS, NEG, UNSUPPORTED, channel_change
from dialogue.holdings import intent
from dialogue.planner import ACTIONS, READS
from dialogue.questions import PRIVATE, URGENT, declined_lookup
from dialogue.refusals import forbidden
from dialogue.rewrite import product_terms
from dialogue.routing import public_scope
from dialogue.teams import team

ACCOUNT = re.compile(r"\b(?:savings?|accounts?|khaat[ae]|khat[ae])\b|बचत|खात[ाे]|अकाउंट")
DEBIT = re.compile(r"\bdebit\s+card\b|डेबिट कार्ड")
CARD = re.compile(r"\bcard\b|कार्ड")
CREDIT = re.compile(r"\bcredit\s+card\b|क्रेडिट कार्ड")
FD = re.compile(r"\b(?:fd|fixed deposit)\b|एफडी|सावधि जमा")
EMI = re.compile(r"\b(?:emis?|instalments?|installments?|kisht\w*)\b|ईएमआई|किस्त")
LOAN = re.compile(r"\bloan\b|लोन|ऋण")
LATEST = re.compile(
    r"\b(?:last|recent|latest|aakhri|akhri|pichhla|pichla)\b|आखि?री|आख़िरी|पिछला|हाल (?:का|की)|ताज़ा"
)
TXN = re.compile(r"\b(?:transactions?|txn|len[ -]?den)\b|लेन[ -]?देन|ट्रांजैक्शन")
DEDUCTION = re.compile(
    r"\b(?:debit(?:ed)?|deduction|deducted|kata|kate|kati|katauti)\b|डेबिट|कटौती|कट[ेीा]"
)
REFERENCE = re.compile(
    r"\b(?:it|its|that|same|this|one|those|usi|is[ie]|ispe|uspe|uski|woh|wahi|us par)\b|उसी|इस[से]|उस[से]|उस पर|उसका|उसकी|वही"
)
DETAIL = re.compile(
    r"\b(?:nominee|payout|proceeds|registered|address|replacement|delivery|courier|tracking|history|international|abroad|lounge|points?|waiver|refund|opening date|overdraft|reschedule|shift|bounce|settled|settlement|dispute|fraud)\b|नामांक|कूरियर|विदेश|जुर्माना|पॉइंट|खोलने|फँस"
)
STATUS = re.compile(
    r"\b(?:enabled|disabled|active|blocked|status|use|working|works?|allowed|check|chal\w*|band hai)\b|चालू है|बंद है|स्थिति|चल[ेा]|इस्तेमाल|जाँच|देख"
)
ACCOUNT_READS = {"balance", "account_type", "transactions", "last_debit"}


def account_slot(q, previous):
    """Prefer the most recent explicit ordinal, including an in-turn correction."""
    matches = list(
        re.finditer(
            r"\b(primary|main(?= (?:account|saving|kha?at))|first|pehl[ae]|pahl[ae]|secondary|second|do?osr[ae]|dusr[ae])\b|मुख्य|पहल[ेा]|दूसर[ेा]",
            q,
        )
    )
    if not matches:
        return previous
    return 2 if re.match("se|d|द", matches[-1][0]) else 1


def family(q, holding):
    for pattern, name in (
        (DEBIT, "debit"),
        (CREDIT, "credit"),
        (FD, "fd"),
        (EMI, "loan"),
        (LOAN, "loan"),
        (ACCOUNT, "saving"),
    ):
        if pattern.search(q):
            return name
    if not CARD.search(q) and (
        TXN.search(q) or DEDUCTION.search(q) and LATEST.search(q)
    ):
        return "saving"
    if CARD.search(q) and holding not in {"debit", "credit"}:
        return ""
    return holding


def capability(q, holding="", previous=""):
    """A closed field, 'clarify' for ambiguity, or None for unsupported work."""
    if (
        not q
        or forbidden(q)
        or URGENT.search(q)
        or public_scope(q)
        or DETAIL.search(q)
        or declined_lookup(q)
    ):
        return None
    if re.search(
        r"pending|failed|revers(?:al|ed)|refund|certificate|settle|क्यों|वापस|why|kyun",
        q,
    ):
        return None
    subject = family(q, holding)
    channel = any(re.search(p, q) for p in CHANNELS.values()) or re.search(
        r"\b(?:shop|swipe)\b|दुकान|मशीन", q
    )
    own = (
        PRIVATE.search(q)
        or re.search(r"\b(?:have i|i have|i paid|do i owe)\b", q)
        or holding
        and subject == holding
    )
    if re.search(
        r"\b(?:if i|how (?:can|do) i|how to|would|could i open|agar|kaise|apply|open|new|options?|benefits?|maximum|minimum)\b|अगर|यदि|खोल|न्यूनतम|कैसे",
        q,
    ):
        return None
    if (
        subject == "debit"
        and not channel
        and re.search(
            r"block (?:status|state)|is .{0,20}blocked|ब्लॉक है|ब्लॉक स्थिति|block hai", q
        )
    ):
        return "debit_status" if own else "clarify"
    if subject == "debit" and channel:
        if re.search(
            r"\blimit|transaction|cashback|withdrawal amount|लिमिट|सीमा|लेनदेन", q
        ):
            return None
        if STATUS.search(q) and not re.search(
            r"\b(?:enable|disable|turn|switch|kar\w*)\b|कर (?:दो|दीजिए)", q
        ):
            return "switches"
    if re.search(
        r"\b(?:block|freeze|unblock|disable|enable|turn (?:on|off)|switch (?:on|off)|(?:turn|switch) .{1,36} (?:on|off)|band kar\w*|cha?alu kar\w*)\b|ब्लॉक|बंद कर|चालू कर",
        q,
    ):
        if re.search(
            r"\b(?:is|was|are|whether|check|status|can i|should i)\b|है क्या|चालू है|बंद है",
            q,
        ):
            return "clarify"
        if re.search(NEG + "|" + UNSUPPORTED, q):
            return None
        if subject != "debit":
            return "clarify"
        change = channel_change(q, None)
        if change and change[0] in ACTIONS:
            return change[0]
        if not channel and re.search(r"\bunblock\b", q):
            return "unblock"
        if not channel and re.search(r"\b(?:block|freeze)\b|ब्लॉक|बंद कर", q):
            return "block"
        return "clarify"
    if product_terms(q) and not (
        subject == "fd" and own and re.search(r"rate|interest|byaj|byaaj|ब्याज|दर", q)
    ):
        return None
    if subject == "saving" and own:
        if re.search(
            r"\b(?:above|below|yesterday|week|both|all|ledger|hold|salary|credit only|limits?|fees?|charges?|statement)\b|कल |दोनों|वेतन",
            q,
        ):
            return None
        if re.search(r"type|kind|variant|prakaar|किस तरह|प्रकार|किस किस्म", q):
            return "account_type"
        if LATEST.search(q) or TXN.search(q) or DEDUCTION.search(q):
            if re.search(r"\bcredit\b|क्रेडिट", q):
                return "transactions" if DEDUCTION.search(q) else "clarify"
            if DEDUCTION.search(q):
                return (
                    "last_debit"
                    if LATEST.search(q)
                    or TXN.search(q)
                    or re.search(r"कट|kata|deducted|debited", q)
                    else "clarify"
                )
            if TXN.search(q):
                return "transactions"
            if LATEST.search(q):
                return (
                    previous
                    if previous in {"transactions", "last_debit"}
                    else "clarify"
                )
        if re.search(
            r"balance|money|paisa|paise|बैलेंस|पैस|शेष|how much (?:is|do i have) in|"
            r"(?:खाते|अकाउंट) में कितना है|(?:account|khate) (?:mein|me) kitna hai",
            q,
        ):
            return "balance"
        if previous in ACCOUNT_READS and account_slot(q, None):
            return previous
    if subject == "debit" and own:
        if channel:
            return "switches"
        if re.search(
            r"last (?:four|4)|आखिरी चार|अंतिम चार|status|blocked|active|स्थिति|usable", q
        ):
            return "debit_status"
    if subject == "credit" and own:
        if re.search(r"bill|statement|बिल|स्टेटमेंट", q) and re.search(
            r"date|when|kab|तारीख|कब", q
        ):
            return "statement"
        if re.search(r"limit|लिमिट|सीमा", q):
            return "cc_available"
        if re.search(r"due|payment|pay|देय|भुगतान", q) and re.search(
            r"date|when|kab|तारीख|कब", q
        ):
            return "due_first"
        if re.search(r"owe|outstanding|balance|dues?|बकाया|बाकी", q):
            return "cc_payment"
    if subject == "fd" and own:
        if re.search(r"rate|interest|byaj|byaaj|ब्याज|दर", q):
            return "fd_rate"
        if re.search(r"matur|expire|परिपक्व|पूरी|तारीख|कब|kab", q):
            return "fd_maturity"
        if re.search(r"balance|amount|paisa|paise|बैलेंस|पैस|राशि", q):
            return "fd_summary"
    if subject == "loan" and own:
        if (
            EMI.search(q)
            or previous in {"emi_due", "emi_counts"}
            and not LOAN.search(q)
        ):
            if re.search(
                r"count|remaining|left|how many|kitni|कितनी|बाकी|बची", q
            ) and re.search(r"paid|remaining|left|count|बाकी|बची|चुका|baaki|bachi", q):
                return "emi_counts"
            if EMI.search(q) and not re.search(r"paid|debited|failed|कटा|कटी", q):
                return "emi_due"
        if re.search(r"outstanding|balance|बकाया|बाकी|baaki", q):
            return "loan_outstanding"
    if (
        REFERENCE.search(q)
        and len(q.split()) <= 4
        and not re.search(r"rate|fee|cost|charge|tenure|price|limit|nominee|पैसे|शुल्क", q)
    ):
        return "clarify"
    request = intent(q, subject)
    if request and request.intent in READS.values():
        return request.intent
    if (
        (REFERENCE.search(q) or LATEST.search(q) or own)
        and (
            STATUS.search(q)
            or LATEST.search(q)
            or TXN.search(q)
            or re.search(r"\b(?:balance|type|which one|details?)\b|बैलेंस|जानकारी", q)
        )
        and team(q) not in {"Payments", "Investments & Insurance", "Disputes", "Fraud"}
    ):
        return "clarify"
    return None
