"""Frozen public menu. All three forms must name the same product and conditions.

Selection follows the organiser's public journeys and families of published
terms. No learned frequencies or semantic nearest-neighbour cache hits.
"""

import hashlib
import re
from functools import cache
from pathlib import Path

from dialogue.answers import Reply, approved_passages
from dialogue.relations import relations
from kb.phrasing import normalise
from kb.search import DATE
from kb.support import SUPPORT

# Anchor, option attribute, exact English / Hindi / Roman Hindi intents.
# All remaining words are significant, including variant, audience and direction.
MENU = (
    (
        "rates-1-1-9",
        "minimum balance",
        "Royale savings minimum balance",
        "रॉयल बचत खाते का न्यूनतम बैलेंस",
        "Royale savings ka minimum balance",
    ),
    (
        "rates-1-1-10",
        "minimum balance",
        "Platinum savings minimum balance",
        "प्लैटिनम बचत खाते का न्यूनतम बैलेंस",
        "Platinum savings ka minimum balance",
    ),
    (
        "rates-1-1-12",
        "minimum balance",
        "Swadesh savings minimum balance",
        "स्वदेश बचत खाते का न्यूनतम बैलेंस",
        "Swadesh savings ka minimum balance",
    ),
    (
        "casa-p190",
        "age",
        "minimum age for digital savings",
        "डिजिटल बचत खाते की न्यूनतम उम्र",
        "Digital savings ke liye minimum age",
    ),
    (
        "casa-p195",
        "documents",
        "documents for digital savings",
        "डिजिटल बचत खाते के लिए दस्तावेज",
        "Digital savings ke documents",
    ),
    (
        "casa-p4",
        "lounge",
        "Royale savings lounge access",
        "रॉयल बचत खाते की लाउंज सुविधा",
        "Royale savings ka lounge access",
    ),
    ("casa-p948", "tenure", "fixed deposit tenure", "एफडी की अवधि", "FD ka tenure"),
    (
        "casa-p949",
        "deposit amount",
        "minimum fixed deposit amount",
        "एफडी की न्यूनतम राशि",
        "FD ki minimum amount",
    ),
    (
        "casa-p956",
        "instalment",
        "minimum monthly RD instalment",
        "आरडी की न्यूनतम मासिक किस्त",
        "RD ki minimum monthly kist",
    ),
    (
        "casa-p961",
        "deposit currency",
        "FCNR deposit currencies",
        "एफसीएनआर जमा की मुद्राएं",
        "FCNR deposit ki currencies",
    ),
    (
        "casa-p972",
        "interest",
        "interest basis for FD overdraft",
        "एफडी ओवरड्राफ्ट का ब्याज किस रकम पर लगता है",
        "FD overdraft ka interest kis amount par lagta hai",
    ),
    (
        "assets-p7",
        "amount",
        "maximum personal loan amount",
        "पर्सनल लोन की अधिकतम राशि",
        "Personal loan ki maximum amount",
    ),
    (
        "assets-p9",
        "tenure",
        "personal loan tenure",
        "पर्सनल लोन की अवधि",
        "Personal loan ka tenure",
    ),
    (
        "assets-p14",
        "collateral",
        "personal loan collateral requirement",
        "पर्सनल लोन में गिरवी की शर्त",
        "Personal loan ke liye collateral chahiye",
    ),
    (
        "rates-3-1-15",
        "processing",
        "personal loan processing fee",
        "पर्सनल लोन की प्रोसेसिंग फीस",
        "Personal loan ki processing fee",
    ),
    (
        "assets-p554",
        "amount",
        "minimum gold loan amount",
        "गोल्ड लोन की न्यूनतम राशि",
        "Gold loan ki minimum amount",
    ),
    (
        "assets-p565",
        "purity",
        "gold loan purity requirement",
        "गोल्ड लोन में सोने की शुद्धता",
        "Gold loan ke liye purity",
    ),
    (
        "rates-4-0-11",
        "processing",
        "education loan processing charges",
        "शिक्षा ऋण का प्रोसेसिंग शुल्क",
        "Education loan ki processing fee",
    ),
    (
        "rates-5-0-29",
        "late payment",
        "credit card late payment charges",
        "क्रेडिट कार्ड पर देर से भुगतान का शुल्क",
        "Credit card ki late payment fee",
    ),
    (
        "rates-5-0-30",
        "overlimit",
        "credit card overlimit charge",
        "क्रेडिट कार्ड पर लिमिट पार करने का शुल्क",
        "Credit card ki overlimit fee",
    ),
    (
        "rates-5-0-27",
        "cash advance",
        "credit card cash advance fee",
        "क्रेडिट कार्ड पर कैश एडवांस शुल्क",
        "Credit card ki cash advance fee",
    ),
    (
        "rates-5-0-2",
        "fee",
        "Altura annual fee",
        "आल्टुरा की सालाना फीस",
        "Altura ki annual fee",
    ),
    (
        "rates-5-0-3",
        "fee",
        "Altura Plus annual fee",
        "आल्टुरा प्लस की सालाना फीस",
        "Altura Plus ki annual fee",
    ),
    (
        "rates-5-0-5",
        "fee",
        "Zenith annual fee",
        "जेनिथ की सालाना फीस",
        "Zenith ki annual fee",
    ),
    (
        "rates-5-0-6",
        "fee",
        "Zenith Plus annual fee",
        "जेनिथ प्लस की सालाना फीस",
        "Zenith Plus ki annual fee",
    ),
    (
        "rates-5-0-35",
        "reward redemption",
        "credit card reward redemption fee",
        "क्रेडिट कार्ड रिवॉर्ड रिडेम्प्शन फीस",
        "Credit card reward redemption ki fee",
    ),
    (
        "rates-5-0-37",
        "duplicate statement",
        "duplicate credit card statement fee",
        "क्रेडिट कार्ड के डुप्लीकेट स्टेटमेंट की फीस",
        "Duplicate credit card statement ki fee",
    ),
    (
        "rates-7-0-5",
        "outward",
        "outward NEFT charges",
        "एनईएफटी भेजने का शुल्क",
        "NEFT bhejne ki fee",
    ),
    (
        "rates-7-0-6",
        "outward",
        "outward IMPS charges",
        "आईएमपीएस भेजने का शुल्क",
        "IMPS bhejne ki fee",
    ),
    (
        "rates-7-0-7",
        "inward",
        "inward RTGS charges",
        "आरटीजीएस पाने का शुल्क",
        "RTGS receive karne ki fee",
    ),
    (
        "rates-7-0-13",
        "cheque book issue",
        "cheque book issue fee",
        "चेक बुक जारी करने का शुल्क",
        "Cheque book issue ki fee",
    ),
    (
        "mf-p14",
        "investment",
        "minimum mutual fund investment",
        "म्यूचुअल फंड में न्यूनतम निवेश",
        "Mutual fund mein minimum investment",
    ),
    (
        "mf-p11",
        "redemption",
        "mutual fund redemption",
        "म्यूचुअल फंड रिडेम्प्शन",
        "Mutual funds ka redemption",
    ),
)

KB = Path(__file__).resolve().parents[1] / "data/kb/passages.jsonl"
DIGEST = "a505b168466ab6f8a7f7189c2f3650068ae1e205e983db2936e4c41262cd30cf"


def key(q):
    q = normalise(q).strip(" ?!.।")
    q = re.sub(
        r"^(?:please |can you |could you )?(?:tell me |what is |what are |how much is |how much are )?(?:the )?",
        "",
        q,
    )
    q = re.sub(
        r" (?:please|kitn[ai] hai|kya hai|batao|bataiye|कितन[ाी] है|क्या है|बताएं|बताइए)$",
        "",
        q,
    )
    return " ".join(q.split())


def valid():
    # Recheck disk even after warmup. The pinned corpus is under 1 MB.
    try:
        return hashlib.sha256(KB.read_bytes()).hexdigest() == DIGEST
    except OSError:
        return False


@cache
def entries():
    sources = approved_passages()
    result = {}
    for anchor, attribute, *forms in MENU:
        rows = tuple(sources[k] for k in (anchor, *SUPPORT.get(anchor, ())))
        (fact,) = [f for f in relations(rows[0], forms[0]) if f.attribute == attribute]
        if any(p["page"] and p["effective_date"] != DATE for p in rows):
            raise ValueError("Stale date")
        result[anchor] = (fact, forms, rows)
    if len(result) != len(MENU):
        raise ValueError("Repeated anchor")
    return result


@cache
def lookup():
    names = {}
    for anchor, (_, forms, _) in entries().items():
        for form in forms:
            if names.setdefault(key(form), anchor) != anchor:
                raise ValueError("Ambiguous public intent")
    return names


def render(anchor, lang):
    fact, _, rows = entries()[anchor]
    text = fact.spoken(lang)
    if any(p["page"] for p in rows):
        text += (
            " "
            + {
                "en": f"Effective {DATE}.",
                "hi": f"{DATE} से लागू।",
                "hinglish": f"{DATE} se lagu.",
            }[lang]
        )
    return Reply(lang, "answer", text, citations=rows)


def match(q, lang):
    if valid() and (anchor := lookup().get(key(q))):
        return render(anchor, lang)
    return None
