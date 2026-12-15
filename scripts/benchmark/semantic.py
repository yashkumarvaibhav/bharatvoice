"""Synthetic paired controls for the production composer. No API calls."""

import json

from dialogue.answers import approved_passages
from dialogue.claims import compose
from dialogue.grounding import Rejected
from scripts.benchmark.check_claims import measure as historical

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


def proposal(key, text, aspect="feature", conditions=""):
    return {
        "id": key,
        "quote": approved_passages()[key]["text"],
        "aspect": aspect,
        "conditions": conditions,
        "text": text,
    }


def measure():
    from scripts.benchmark.condition_probes import measure as conditions

    negative = conditions()
    positive = []
    for key, q, subject, attribute, examples in PROSE:
        for lang, text in zip(("en", "hi", "hinglish"), examples, strict=True):
            part = proposal(key, text, attribute, subject)
            try:
                reply = compose(
                    q,
                    lang,
                    [approved_passages()[key]],
                    {"claims": [part], "missing": "", "clarify": ""},
                    {},
                )
                reason = reply.kind
            except Rejected as exc:
                reason = str(exc)
            positive.append({"id": key, "language": lang, "result": reason})
    return {
        "bank": "SIMULATED",
        "historical": historical(),
        "rejected": negative["rejected"],
        "accepted": sum(r["result"] == "answer" for r in positive),
        "mutations": negative["rows"],
        "paraphrases": positive,
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, ensure_ascii=False))
