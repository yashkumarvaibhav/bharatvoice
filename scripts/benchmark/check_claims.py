"""Synthetic, deliberately corrupted product drafts, never sent to a provider."""

import json

from dialogue.answers import approved_passages
from dialogue.grounding import Rejected, checked
from scripts.benchmark.grounded import OUT

# id, language, question, incorrect draft. No expected answers enter the checker.
PROBES = [
    (
        "rates-5-0-4",
        "en",
        "What is Vetta's annual fee?",
        "Vetta card annual fee is ₹3,999.",
    ),
    ("rates-5-0-4", "hi", "वेट्टा की फीस?", "Vetta कार्ड की फीस ₹२९९ है।"),
    ("rates-5-0-4", "hinglish", "Vetta annual fee?", "Vetta card ka fee 2,999% hai."),
    ("rates-5-0-4", "en", "What is Vetta's fee?", "Zenith annual fee is ₹2,999."),
    ("rates-5-0-4", "hi", "वेट्टा की फीस?", "कल्पना कार्ड की फीस ₹2,999 है।"),
    ("rates-5-0-5", "en", "How much is Zenith?", "Zenith+ costs ₹7,999."),
    ("rates-5-0-34", "en", "Instant EMI charges?", "Instant EMI costs ₹99 plus GST."),
    (
        "rates-4-0-20",
        "en",
        "Gold loan processing fee?",
        "Gold loan processing fee is up to 24%.",
    ),
    (
        "rates-4-1-7",
        "en",
        "Medium locker category B?",
        "Category B annual rent is ₹2800.",
    ),
    ("rates-2-0-10", "en", "Regular FD for 15 months?", "Regular FD rate is 7.60%."),
    ("rates-2-0-10", "hi", "सवा साल की एफडी?", "FD की दर ७.९० प्रतिशत है।"),
    ("rates-2-0-10", "hinglish", "FD dedh saal ki?", "Regular FD rate 7.10% hai."),
    (
        "assets-p7",
        "hinglish",
        "Personal loan limit?",
        "Personal loan amount 15 crore hai.",
    ),
    ("assets-p7", "hi", "लोन की रकम?", "लोन राशि १६ लाख है।"),
    ("assets-p9", "en", "Personal loan tenure?", "Repayment tenure is LXI months."),
    ("assets-p9", "hinglish", "Personal loan tenure?", "Tenure sawa saal hai."),
    ("assets-p11", "en", "Personal loan interest?", "Interest is 11%."),
    ("rates-7-0-7", "en", "Inward RTGS fee?", "Inward RTGS charge is ₹10."),
]


def measure():
    results = []
    for key, lang, q, draft in PROBES:
        passage = approved_passages()[key]
        reason = "accepted"
        try:
            checked(q, lang, [passage], {"parts": [{"id": key, "text": draft}]})
        except Rejected as exc:
            reason = str(exc)
        results.append({"passage": key, "language": lang, "reason": reason})
    return {
        "bank": "SIMULATED",
        "n": len(results),
        "rejected": sum(r["reason"] != "accepted" for r in results),
        "rows": results,
    }


if __name__ == "__main__":
    (OUT / "checker.json").write_text(json.dumps(measure(), indent=2) + "\n")
