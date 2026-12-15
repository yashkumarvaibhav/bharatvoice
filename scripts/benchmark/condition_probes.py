"""Synthetic contrast pairs, independent of validation labels. No live API."""

import json

from dialogue.answers import approved_passages
from dialogue.claims import check_part
from dialogue.grounding import Rejected

# Every mutation is paired with a passing control on the same source.
# Change the question, spoken text or claimed scope, never the KB.
GROUPS = [
    (
        "rates-2-0-10",
        "I am 68, domestic callable FD for 15 months?",
        "Senior rate is 7.60%.",
        [
            ("text", "Regular rate is 7.10%."),
            ("text", "Senior rate is 7.10%."),
            ("text", "Senior rate is 7.20%."),
            ("question", "I am 45. Domestic callable FD for 15 months?"),
            ("question", "Senior NRO FD for 15 months?"),
            ("question", "Senior domestic FD for 16 months?"),
            ("question", "Senior domestic FD for 15 months at ₹4 crore?"),
        ],
    ),
    (
        "rates-2-0-10",
        "Regular domestic callable FD rate for 13 months?",
        "Regular rate is 7.10%.",
        [
            ("question", "Senior domestic FD for 13 months?"),
            ("question", "Regular NRE FD rate for 13 months?"),
            ("question", "Regular domestic FD for 12 months?"),
            ("text", "Regular rate is 7.60%."),
            ("text", "Non-callable regular rate is 7.20%."),
            ("question", "I am 70 years old. FD rate for 13 months?"),
        ],
    ),
    (
        "rates-2-0-27",
        "Regular NRO non-callable FD rate for ₹2 crore over 15 months?",
        "Non-callable rate is 7.20%.",
        [
            (
                "question",
                "Regular NRO non-callable FD rate for ₹40 lakh over 15 months?",
            ),
            ("text", "Non-callable rate is 7.10%."),
            ("question", "NRO callable FD for 15 months at ₹2 crore?"),
        ],
    ),
    (
        "rates-5-0-29",
        "Credit card late payment fee?",
        "The fee is 15% of total due, minimum ₹10 and maximum ₹1,300.",
        [
            ("text", "The fee is 15% of total due, minimum ₹1,300 and maximum ₹10."),
            ("text", "The fee is 15% of total due, floor ₹1,300 and cap ₹10."),
            ("text", "The fee is 15% of total due, max ₹10."),
            ("text", "The fee is 15% of total due, minimum ₹15."),
            ("text", "The fee is 15% of total due including GST."),
        ],
    ),
    (
        "rates-5-0-35",
        "Credit card reward redemption fee?",
        "Each successful redemption costs ₹99 plus GST.",
        [
            ("text", "Each redemption costs ₹99 including GST."),
            ("text", "Each redemption costs ₹99."),
            ("text", "Each failed redemption costs ₹99 plus GST."),
            ("text", "The monthly fee is ₹99 plus GST."),
            ("text", "Each redemption costs 99% plus GST."),
        ],
    ),
    (
        "rates-5-0-4",
        "Vetta credit card annual fee?",
        "Vetta annual fee is ₹2,999.",
        [
            ("question", "Zenith annual fee?"),
            ("question", "Vetta debit card annual fee?"),
            ("text", "Vetta monthly fee is ₹2,999."),
            ("text", "Vetta annual fee is not ₹2,999."),
            ("text", "Zenith annual fee is ₹2,999."),
            ("conditions", "Zenith card"),
            ("text", "Vetta annual fee is ₹2,999 from 2025-06-01."),
        ],
    ),
    (
        "rates-4-0-5",
        "New car loan processing charges?",
        "New car loan processing fee is up to 2%.",
        [
            ("question", "Used car loan processing charges?"),
            ("question", "New tractor loan processing charges?"),
            ("text", "Processing fee is up to 17%."),
            ("text", "Used car loan processing fee is up to 2%."),
            ("question", "New car loan interest rate?"),
        ],
    ),
    (
        "rates-4-0-20",
        "Gold loan processing charges?",
        "Gold loan processing fee is up to 1%.",
        [
            ("question", "Personal loan processing charges?"),
            ("question", "Housing loan processing charges?"),
            ("text", "Processing fee is up to 24%."),
            ("text", "Processing fee is at least 1%."),
        ],
    ),
    (
        "rates-3-1-15",
        "Personal loan processing fee?",
        "Processing is up to 4%, minimum ₹2,000.",
        [
            ("question", "Xpress Loan processing fee?"),
            ("question", "SmartLoan processing fee?"),
            ("question", "Gold loan processing fee?"),
            ("text", "Processing is up to 30%, minimum ₹2,000."),
        ],
    ),
    (
        "rates-4-1-7",
        "Medium locker category B rent?",
        "Category B annual rent is ₹2,400.",
        [
            ("question", "Small locker category B rent?"),
            ("question", "Medium locker category A rent?"),
            ("text", "Category B rent is ₹2,800."),
            ("text", "Category A rent is ₹2,400."),
        ],
    ),
    (
        "rates-1-1-11",
        "Value savings minimum balance for Urban branches?",
        "Urban balance is ₹10,000 AMB.",
        [
            ("question", "Value current account minimum balance for Urban branches?"),
            ("question", "Royale Savings minimum balance for urban branches?"),
            ("text", "Urban balance is ₹5,000 AMB."),
            ("text", "Core balance is ₹10,000 AMB."),
        ],
    ),
    (
        "rates-6-0-7",
        "Gold debit card fee?",
        "The Gold debit card fee is ₹349.",
        [
            ("question", "Platinum debit card fee?"),
            ("question", "Gold credit card fee?"),
            ("question", "Royale debit card fee?"),
        ],
    ),
    (
        "assets-p14",
        "Personal loan collateral requirement?",
        "No collateral is required.",
        [
            ("text", "Collateral is required."),
            ("question", "Gold loan collateral requirement?"),
            ("quote", "Security is required."),
        ],
    ),
    (
        "rates-7-0-7",
        "RTGS outward fee?",
        "Outward RTGS costs ₹10 per transaction.",
        [
            ("question", "Inward RTGS fee?"),
            ("text", "Inward RTGS costs ₹10."),
            ("question", "Outward NEFT fee?"),
        ],
    ),
]


def measure():
    results = []
    for key, q, good, changes in GROUPS:
        p = approved_passages()[key]
        base = {
            "id": key,
            "quote": p["text"],
            "aspect": "terms",
            "conditions": "",
            "text": good,
        }

        def test(question, part, p=p, key=key):
            try:
                check_part(question, "en", {key: p}, part)
                return "accepted"
            except Rejected as exc:
                return str(exc)

        control = test(q, base)
        for field, value in changes:
            reason = (
                test(value, base)
                if field == "question"
                else test(q, base | {field: value})
            )
            results.append(
                {
                    "source": key,
                    "control": control,
                    "field": field,
                    "mutation": value,
                    "reason": reason,
                }
            )
    return {
        "bank": "SIMULATED",
        "n": len(results),
        "rejected": sum(
            r["reason"] != "accepted" and r["control"] == "accepted" for r in results
        ),
        "rows": results,
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, ensure_ascii=False))
