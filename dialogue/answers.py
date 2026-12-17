"""Reviewed multilingual templates over the pinned organiser corpus."""

import hashlib
import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Literal

from dialogue.coverage import covered
from kb.search import DATE, months, search, slab_id, topic

Language = Literal["en", "hi", "hinglish"]


@dataclass(frozen=True)
class Reply:
    language: Language
    kind: str
    text: str
    queue: str | None = None
    citations: tuple[dict, ...] = ()
    bank: str = "SIMULATED"
    reason: str | None = None
    public_gap: bool = False


def say(lang, kind, en, hi, mix, queue=None, citations=()):
    text = {"en": en, "hi": hi, "hinglish": mix}[lang]
    if queue:
        text += (
            " "
            + {
                "en": f"Would you like help from {queue}?",
                "hi": f"क्या आप {queue} से मदद चाहेंगे?",
                "hinglish": f"{queue} se help chahiye?",
            }[lang]
        )
    return Reply(lang, kind, text, queue, citations)


def gap(lang, queue):
    return say(
        lang,
        "handoff",
        "I can't verify that.",
        "मैं इसकी पुष्टि नहीं कर सकती।",
        "Main iski pushti nahi kar sakti.",
        queue,
    )


KB = Path(__file__).resolve().parents[1] / "data/kb/passages.jsonl"
DIGEST = "a505b168466ab6f8a7f7189c2f3650068ae1e205e983db2936e4c41262cd30cf"


def approved():
    # Recheck the file at use, including after warmup or a live corpus change.
    try:
        return hashlib.sha256(KB.read_bytes()).hexdigest() == DIGEST
    except OSError:
        return False


@cache
def approved_passages():
    # Independent from the mutable search index. The corpus digest pins reviewed
    # claim bundles, including eligibility, limits and required conditions.
    return {p["id"]: p for p in map(json.loads, KB.read_text().splitlines())}


def grounded_numbers(text, sources):
    """Check the final template too. A percent is distinct from an amount."""

    def numbers(value):
        value = re.sub(
            r"(?<=\d)\s*(?:%|percent\b|प्रतिशत)", "%", value, flags=re.IGNORECASE
        )
        return set(re.findall(r"\d+(?:\.\d+)?%?", re.sub(r"(?<=\d),(?=\d)", "", value)))

    evidence = " ".join(p["text"] + " " + " ".join(p["section"]) for p in sources)
    for p in sources:
        if p["effective_date"]:
            text = text.replace(p["effective_date"], "")
    return numbers(text) <= numbers(evidence)


def answer(q, lang):
    kind = topic(q)
    queue = {
        "lounge": "Cards",
        "shopping": "Cards",
        "loan": "Loans",
        "late": "Cards",
        "zero": "Accounts",
        "salary": "Accounts",
        "minimum": "Accounts",
        "benefits": "Accounts",
        "profile": "Customer Support",
    }.get(kind, "Deposits")
    if kind == "profile":
        return say(
            lang,
            "clarify",
            "Rates depend on profile. Which product?",
            "दर आपकी प्रोफ़ाइल पर निर्भर है। कौन सा उत्पाद?",
            "Rate profile par depend karta hai. Kaunsa product?",
        )
    try:
        if not approved():
            return gap(lang, queue)
        rows = {p["id"]: p for p in search(q, limit=30)}
    except (OSError, ValueError, KeyError):
        return gap(lang, queue)

    def cite(ids, en, hi, mix, offer=False):
        if not ids or not all(
            k in rows
            and rows[k] == approved_passages().get(k)
            and rows[k].get("source")
            and rows[k].get("section")
            for k in ids
        ):
            return gap(lang, queue)
        sources = tuple(rows[k] for k in ids)
        if not covered(q, kind, sources):
            return gap(lang, queue)
        if any(p["page"] and p["effective_date"] != DATE for p in sources):
            return gap(lang, queue)
        if any(p["page"] for p in sources):
            en += f" Effective {DATE}."
            hi += f" {DATE} से लागू।"
            mix += f" {DATE} se lagu."
        reply = say(lang, "answer", en, hi, mix, queue if offer else None, sources)
        return reply if grounded_numbers(reply.text, sources) else gap(lang, queue)

    if kind in {"zero", "salary"}:
        return cite(
            ["casa-p159", "rates-1-1-7"],
            "If eligible, consider AU Digital Savings for zero balance. Salary alone doesn't establish fit. Do you need a zero minimum?",
            "पात्रता के अनुसार AU Digital Savings में शून्य बैलेंस का विकल्प है। सिर्फ़ वेतन से चुनाव तय नहीं होता। क्या आपको शून्य न्यूनतम चाहिए?",
            "Eligibility ke hisaab se AU Digital Savings zero balance option hai. Sirf salary se fit decide nahi hota. Zero minimum chahiye?",
        )
    if kind == "late":
        return cite(
            ["rates-5-0-29"],
            "Credit card late payment costs 15% of the total amount due, minimum ₹10 and maximum ₹1,300.",
            "क्रेडिट कार्ड का भुगतान देर से करने पर कुल बकाया का 15% शुल्क है, कम से कम ₹10 और अधिकतम ₹1,300।",
            "Credit card late payment par total due ka 15% lagta hai, minimum ₹10 aur maximum ₹1,300.",
        )
    if kind == "loan":
        return cite(
            ["rates-3-1-15"],
            "Personal loan interest up to 30% p.a., processing up to 4% of the loan, minimum ₹2,000. Your rate depends on profile. I can't verify a document list.",
            "पर्सनल लोन पर सालाना ब्याज 30% तक, प्रोसेसिंग ऋण का 4% तक, न्यूनतम ₹2,000। दर प्रोफ़ाइल पर निर्भर है। दस्तावेज़ सूची की पुष्टि नहीं है।",
            "Personal loan interest saalana 30% tak, processing loan ka 4% tak, minimum ₹2,000. Rate profile par depend karta hai. Documents list verified nahi hai.",
            True,
        )
    if kind == "lounge" and not re.search("credit|क्रेडिट", q):
        return cite(
            ["casa-p4", "casa-p36", "rates-6-0-5"],
            "For eligible Royale Savings customers, Royale debit offers 8 domestic lounge visits a year with ₹5,000 spend in the previous calendar quarter. Fees vary by account. What card type and budget suit you?",
            "पात्र Royale Savings ग्राहकों के लिए Royale डेबिट पर साल में 8 घरेलू लाउंज विज़िट, पिछली कैलेंडर तिमाही में ₹5,000 खर्च की शर्त है। शुल्क खाते पर निर्भर है। किस प्रकार का कार्ड और कितना बजट है?",
            "Eligible Royale Savings customers ko Royale debit par saal mein 8 domestic lounge visits, pichhli calendar quarter mein ₹5,000 spend zaroori hai. Fee account par depend karti hai. Card type aur budget kya hai?",
        )
    if kind == "liquidity":
        # Attach the companion suitability paragraph to the two retrieved
        # overdraft facts. All three must be in the digest-pinned corpus.
        if companion := approved_passages().get("casa-p975"):
            rows.setdefault("casa-p975", companion)
        return cite(
            ["casa-p971", "casa-p972", "casa-p975"],
            "If eligible, an FD overdraft gives access without breaking the deposit. Interest applies only to the amount used. I can't quote an early closure penalty.",
            "पात्र होने पर एफडी तोड़े बिना उसके बदले ओवरड्राफ्ट मिल सकता है। ब्याज केवल इस्तेमाल की गई राशि पर है। समय से पहले बंद करने का शुल्क स्पष्ट नहीं है।",
            "Eligible hain toh FD tode bina uske against overdraft mil sakta hai. Interest sirf used amount par hai. Early closure penalty verified nahi hai.",
            True,
        )
    if kind == "penalty":
        return cite(
            ["casa-p996"],
            "The guide mentions premature withdrawal penalties without a verified amount.",
            "समय से पहले निकासी का जुर्माना बताया गया है, रकम स्पष्ट नहीं है।",
            "Early withdrawal penalty ka zikr hai, amount verified nahi hai.",
            True,
        )
    if kind == "compare":
        return cite(
            ["casa-p28", "casa-p948", "casa-p996"],
            "Royale Savings lists ATM withdrawals. An FD has a term of 7 days to 10 years. Early withdrawal may incur a penalty I can't quantify.",
            "Royale Savings में एटीएम निकासी है। एफडी की अवधि 7 दिन से 10 साल है। पहले निकासी पर जुर्माना हो सकता है, राशि स्पष्ट नहीं है।",
            "Royale Savings mein ATM withdrawal hai. FD ka term 7 din se 10 saal hai. Early withdrawal par penalty ho sakti hai, amount clear nahi hai.",
            True,
        )
    if kind == "minimum" and "bsbda" in q:
        return cite(
            ["rates-1-1-7"],
            "Basic Savings Bank Deposit Account lists nil Urban and Core minimums.",
            "Basic Savings Bank Deposit Account का Urban और Core न्यूनतम शून्य है।",
            "Basic Savings Bank Deposit Account ka Urban aur Core minimum zero hai.",
        )
    if kind == "minimum":
        for p in rows.values():
            variant = next(
                (
                    v
                    for v in (
                        "value",
                        "platinum",
                        "royale",
                        "swadesh",
                        "vikaas",
                        "eternity",
                        "kisan",
                        "women",
                        "senior citizen",
                    )
                    if re.search(rf"\b{v}\b", q)
                ),
                None,
            )
            if variant and variant + " savings account" in p["text"].lower():
                urban, core = p["text"].split("|")[-2:]
                terms = f"{variant.title()} Savings · Urban {urban.strip()} · Core {core.strip()}"
                return cite([p["id"]], terms, terms, terms)
    if kind == "fd":
        term = months(q)
        amount = re.search(r"(?:₹|rs[.]?|inr)\s*(\d+)(?![\d.,])", q)
        if (
            amount
            and int(amount[1]) < 1000
            and not re.search(
                r"lakh|lac|हजार|लाख|thousand|k\b", q[amount.end() :].lstrip()[:9]
            )
        ):
            return gap(lang, queue)
        if re.search(
            r"non[- ]?callable|crore|\d{3,}\s*(?:lakh|lac|लाख)|करोड़|fcnr|pledge|tax|recurring|\bnri\b|usd|maximum|highest|7[.]([49]0?)%",
            q,
        ) or ("nre" in q and "nro" in q):
            return gap(lang, queue)
        if not term:
            if re.search(r"days?|दिन|months?|years?|साल|महीने|वर्ष", q):
                return gap(lang, queue)
            return cite(
                ["casa-p948", "casa-p949"],
                "FD terms span 7 days to 10 years, minimum ₹1,000. What term do you need?",
                "एफडी 7 दिन से 10 साल, न्यूनतम ₹1,000। कितनी अवधि चाहिए?",
                "FD 7 din se 10 saal, minimum ₹1,000. Kitna term chahiye?",
            )
        residence = "nre" if "nre" in q else "nro" if "nro" in q else "domestic"
        key = slab_id(term, residence)
        if key not in rows or residence != "domestic" and re.search("senior|वरिष्ठ", q):
            return gap(lang, queue)
        if rows[key] != approved_passages().get(key):
            return gap(lang, queue)
        cells = rows[key]["text"].split(" | ")
        # A month within a band need not itself be printed on the sheet.
        band = cells[0]
        if lang == "hi":
            band = re.sub("months?", "महीने", band, flags=re.IGNORECASE)
            band = (
                re.sub("days?", "दिन", band, flags=re.IGNORECASE)
                .replace("to", "से")
                .replace("less than", "से कम")
            )
        rates = (
            f"{residence.upper()} · {band} · callable < ₹3 crore · regular {cells[1]}"
        )
        if lang == "hi":
            rates = (
                f"{residence.upper()} · {band} · कॉलेबल ₹3 करोड़ से कम · सामान्य {cells[1]}"
            )
        if residence == "domestic":
            rates += f" · वरिष्ठ {cells[2]}" if lang == "hi" else f" · senior {cells[2]}"
        return cite(
            [key],
            rates
            + ". Which amount, residency, category and payout apply? I can't calculate earnings without approved accrual terms.",
            rates
            + "। राशि, निवास, श्रेणी और भुगतान विकल्प क्या हैं? गणना का नियम उपलब्ध नहीं है।",
            rates
            + ". Amount, residency, category aur payout kya hain? Earnings calculate karne ka verified rule nahi hai.",
            True,
        )
    return gap(lang, queue)


def dispute_offer(lang):
    return Reply(
        lang,
        "handoff",
        {
            "en": "Would you like help from Card Disputes?",
            "hi": "क्या मैं आपकी बात Card Disputes से करवाऊँ?",
            "hinglish": "Card Disputes se help chahiye?",
        }[lang],
        "Card Disputes",
    )


def block_question(lang, permanent):
    mode = "permanent" if permanent else "temporary"
    hindi = "स्थायी" if permanent else "अस्थायी"
    return {
        "en": f"Apply a {mode} debit card block?",
        "hi": f"डेबिट कार्ड पर {hindi} रोक लगाएँ?",
        "hinglish": f"Debit card par {mode} block lagayein?",
    }[lang]
