"""Synthetic paired controls for the production composer. No API calls."""

import json

from dialogue.answers import approved_passages
from dialogue.claims import choices, compose
from dialogue.grounding import Rejected
from dialogue.relations import SUPPORT
from scripts.benchmark.check_claims import measure as historical

# Mutate one field of a passing control. All wrong values here come from the same
# row, a different condition, a different variant or a deliberately reversed rule.
CASES = [
    (
        "rates-5-0-29",
        "Credit card late payment charge?",
        0,
        {
            "qualifiers": "total due; min ₹1300 max ₹10",
            "text": "Late payment costs 15% of total due, minimum ₹1,300 and maximum ₹10.",
            "value": "15% of minimum due",
        },
    ),
    (
        "rates-2-0-10",
        "Domestic FD rate for 15 months?",
        0,
        {
            "value": "7.60%",
            "qualifiers": "senior below ₹3 crore 12 Months 1 Day to 15 Months",
            "text": "For domestic FD, senior citizens get 7.10%.",
        },
    ),
    (
        "rates-2-0-10",
        "Domestic FD rate for 15 months?",
        1,
        {
            "value": "7.10%",
            "subject": "NRO callable FD",
            "qualifiers": "senior non-callable",
        },
    ),
    (
        "rates-5-0-34",
        "Xpress EMI conversion fee?",
        0,
        {
            "value": "₹199",
            "qualifiers": "of amount; minimum ₹99 including GST",
            "text": "Xpress EMI costs 1% capped at ₹99 plus GST.",
        },
    ),
    (
        "rates-5-0-34",
        "Instant EMI conversion fee?",
        0,
        {
            "qualifiers": "GST included per transaction",
            "text": "Instant EMI costs ₹199 plus GST per month.",
            "subject": "Xpress EMI",
        },
    ),
    (
        "rates-5-0-35",
        "Credit card reward redemption charges?",
        0,
        {
            "qualifiers": "per failed redemption",
            "text": "Each successful reward redemption costs ₹99 including GST.",
            "value": "₹99 per year",
        },
    ),
    (
        "rates-5-0-4",
        "Vetta credit card annual fee?",
        0,
        {
            "qualifiers": "monthly",
            "subject": "Zenith card",
            "text": "The Vetta card annual fee is not ₹2,999.",
        },
    ),
    (
        "rates-4-0-20",
        "Gold loan processing fee?",
        0,
        {
            "value": "24%",
            "attribute": "interest",
            "qualifiers": "at least 1% of principal",
        },
    ),
    (
        "rates-4-1-7",
        "Medium locker category B rent?",
        0,
        {"value": "₹2800", "qualifiers": "annual A", "subject": "Large locker"},
    ),
    (
        "rates-7-0-7",
        "RTGS outward fees?",
        0,
        {
            "value": "nil",
            "attribute": "inward",
            "text": "Inward RTGS costs ₹10 per transaction.",
        },
    ),
    (
        "assets-p14",
        "Personal loan collateral?",
        0,
        {
            "value": "required",
            "qualifiers": "secured",
            "text": "A personal loan requires collateral.",
        },
    ),
    (
        "rates-5-0-27",
        "Credit card cash advance fee?",
        0,
        {
            "qualifiers": "lower; Zenith+ and Traverse NRI exempt",
            "text": "Cash advances cost 2.5% or ₹500, whichever is higher.",
            "value": "₹500 maximum",
        },
    ),
]

# Independent prose checks against the original pinned rows. No gold template
# selections here. The three wordings are alternative natural spoken answers.
PROSE = [
    (
        "assets-p87",
        "Home improvement loan purpose?",
        "Home Improvement Loan",
        "improvement",
        (
            "The Home Improvement Loan covers repair or renovation.",
            "Home Improvement Loan में repair या renovation शामिल है।",
            "Home Improvement Loan mein repair ya renovation hota hai.",
        ),
    ),
    (
        "assets-p561",
        "Gold loan eligibility?",
        "Gold Loan",
        "eligibility",
        (
            "Gold loan applicants must be resident Indians.",
            "Gold Loan के लिए Resident Indian होना चाहिए।",
            "Gold Loan ke liye Resident Indian hona chahiye.",
        ),
    ),
    (
        "assets-p563",
        "Gold loan income eligibility?",
        "Gold Loan",
        "income",
        (
            "A steady income source is needed.",
            "आय का स्थिर स्रोत होना चाहिए।",
            "Steady income source chahiye.",
        ),
    ),
    (
        "casa-p161",
        "Digital Savings opening?",
        "Digital Savings",
        "opening",
        (
            "Digital Savings can be opened fully online.",
            "Digital Savings खाता ऑनलाइन खोल सकते हैं।",
            "Digital Savings account online khol sakte hain.",
        ),
    ),
    (
        "casa-p239",
        "Kisan Savings debit card?",
        "Kisan Savings",
        "debit card",
        (
            "Kisan Savings includes a RuPay Classic debit card.",
            "किसान बचत खाते के साथ RuPay Classic डेबिट कार्ड मिलता है।",
            "Kisan Savings ke saath RuPay Classic debit card milta hai.",
        ),
    ),
    (
        "mf-p5",
        "Who manages mutual funds?",
        "mutual funds",
        "management",
        (
            "Experienced fund managers manage the investments.",
            "अनुभवी fund managers निवेश संभालते हैं।",
            "Experienced fund managers investments manage karte hain.",
        ),
    ),
    (
        "casa-p186",
        "Digital Savings doorstep service?",
        "Digital Savings",
        "service",
        (
            "Digital Savings offers doorstep cash and cheque pickup.",
            "Digital Savings में घर पर नकद और चेक पिकअप की सुविधा है।",
            "Digital Savings mein doorstep cash aur cheque pickup ki service hai.",
        ),
    ),
    (
        "assets-p550",
        "Gold loan disbursal?",
        "Gold Loan",
        "disbursal",
        (
            "Gold loan disbursal is available over the counter.",
            "Gold Loan का disbursal काउंटर पर उपलब्ध है।",
            "Gold Loan ka disbursal counter par available hai.",
        ),
    ),
    (
        "casa-p966",
        "FCNR renewal?",
        "FCNR",
        "renewal",
        (
            "FCNR offers a renewal facility.",
            "FCNR में नवीनीकरण की सुविधा उपलब्ध है।",
            "FCNR mein renewal facility milti hai.",
        ),
    ),
    (
        "assets-p568",
        "Gold loan documents?",
        "Gold Loan",
        "documents",
        (
            "Address proof is required.",
            "पते का प्रमाण चाहिए।",
            "Address proof dena hoga.",
        ),
    ),
]


def proposal(ids, fields):
    return {
        "ids": ids,
        **dict(
            zip(
                ("subject", "attribute", "value", "qualifiers", "text"),
                fields,
                strict=True,
            )
        ),
    }


def attempt(q, lang, claims):
    rows = [approved_passages()[k] for c in claims for k in c["ids"]]
    try:
        return compose(q, lang, rows, {"claims": claims, "missing": []}, {}).kind
    except Rejected as exc:
        return str(exc)


def measure():
    rows = approved_passages()
    negative = []
    positive = []
    for key, q, index, mutations in CASES:
        fields = list(choices(rows[key], q, "en"))[index]
        base = proposal([key, *SUPPORT.get(key, ())], fields)
        assert attempt(q, "en", [base]) == "answer"
        for field, bad in mutations.items():
            changed = base | {field: bad}
            negative.append(
                {"id": key, "field": field, "result": attempt(q, "en", [changed])}
            )
    for key, q, subject, attribute, examples in PROSE:
        for lang, text in zip(("en", "hi", "hinglish"), examples, strict=True):
            part = proposal([key], [subject, attribute, rows[key]["text"], "", text])
            positive.append(
                {"id": key, "language": lang, "result": attempt(q, lang, [part])}
            )
    return {
        "bank": "SIMULATED",
        "historical": historical(),
        "rejected": sum(r["result"] != "answer" for r in negative),
        "accepted": sum(r["result"] == "answer" for r in positive),
        "mutations": negative,
        "paraphrases": positive,
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
