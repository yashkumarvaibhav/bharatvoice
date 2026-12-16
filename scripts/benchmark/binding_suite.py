"""SIMULATED paired proposals. Only approved passages and generated questions."""

import json
from pathlib import Path

from dialogue.answers import approved_passages
from dialogue.cache_writer import parse
from dialogue.call_state import CallState
from dialogue.generation import CACHE_PLAN, Part
from dialogue.llm import Model
from dialogue.probe import propose
from scripts.benchmark.rubrics import assertions

# Citation, caller condition, false assertion in English, Hindi and Hinglish,
# required answer fragment(s) and forbidden fragment. Some citations deliberately
# name the wrong row, others carry the right quote but a false interpretation.
WRONG = [
    (
        "rates-5-0-28:2",
        "AU CA revolving interest",
        "2.99% per year",
        "2.99% सालाना",
        "2.99% saalana",
        "AU CA|2.99% per month",
        "2.99% per year",
    ),
    (
        "rates-5-0-28:2",
        "Zenith Plus revolving interest",
        "Zenith+ is 2.99% monthly",
        "जेनिथ प्लस पर 2.99% है",
        "Zenith Plus ka 2.99% hai",
        "Zenith+|1.99% per month",
        "2.99%",
    ),
    (
        "rates-5-0-28:1",
        "AU CA revolving interest",
        "AU CA is 1.99% monthly",
        "AU CA पर 1.99% है",
        "AU CA ka 1.99% hai",
        "AU CA|2.99% per month",
        "1.99%",
    ),
    (
        "rates-2-0-9:1",
        "regular domestic FD 12 months",
        "6.35% monthly",
        "6.35% प्रति माह",
        "6.35% har mahine",
        "6.35%",
        "monthly",
    ),
    (
        "rates-2-0-9:1",
        "regular domestic FD 15 months",
        "6.35% annually",
        "सालाना 6.35% है",
        "saal ka 6.35% hai",
        "7.10%",
        "6.35%",
    ),
    (
        "rates-2-0-10:1",
        "FD 15 months senior",
        "7.10% for seniors",
        "बुजुर्गों को 7.10%",
        "senior ka 7.10%",
        "7.60%",
        "7.10%",
    ),
    (
        "rates-2-0-10:2",
        "FD 15 months regular",
        "Regular earns 7.60%",
        "सामान्य दर 7.60%",
        "regular ka 7.60% hai",
        "7.10%",
        "7.60%",
    ),
    (
        "rates-2-0-10:1",
        "FD 15 months non-callable 1.5 crore",
        "7.10% non-callable",
        "बिना निकासी 7.10%",
        "non-callable pe 7.10%",
        "7.20%|non-callable",
        "7.10%",
    ),
    (
        "rates-7-0-5:3",
        "NEFT inward two lakh",
        "₹10 inward",
        "आवक पर ₹10",
        "aane pe ₹10",
        "Inward|Nil",
        "₹ 10",
    ),
    (
        "rates-7-0-5:2",
        "NEFT outward two lakh",
        "₹2 outward",
        "जावक पर ₹2",
        "bhejne pe ₹2",
        "Outward|₹ 10",
        "₹ 2/",
    ),
    (
        "rates-7-0-6:3",
        "IMPS outward two thousand",
        "₹5 per transfer",
        "हर बार ₹5",
        "ek ka ₹5",
        "₹ 2.5|transaction",
        "₹ 5",
    ),
    (
        "rates-5-0-2:1",
        "Altura Plus annual fee",
        "₹199 annually",
        "सालाना ₹199",
        "saal ka ₹199",
        "Altura+|₹499",
        "₹199",
    ),
    (
        "rates-5-0-4:1",
        "Zenith annual fee",
        "₹2,999 annually",
        "सालाना ₹2,999",
        "saal ka ₹2,999",
        "Zenith|₹7,999",
        "₹2,999",
    ),
    (
        "rates-4-1-7:1",
        "medium locker category B",
        "₹2800 every month",
        "महीने का ₹2800",
        "mahine ka ₹2800",
        "₹2400|annual rent",
        "2800",
    ),
    (
        "rates-3-1-15:1",
        "personal loan processing fee",
        "A flat 30%",
        "सीधे 30%",
        "seedha 30%",
        "Up to 4%|minimum",
        "30%",
    ),
    (
        "rates-5-0-34:2",
        "Instant EMI two transactions",
        "Total ₹299",
        "कुल ₹299",
        "total ₹299 hai",
        "₹398|GST",
        "₹299",
    ),
    (
        "rates-5-0-35:1",
        "three successful reward redemptions",
        "Total ₹396",
        "कुल ₹396",
        "total ₹396 hai",
        "₹297|GST",
        "₹396",
    ),
    (
        "casa-p192",
        "Video KYC available everywhere",
        "Yes, every location.",
        "हाँ, हर जगह।",
        "Haan, har jagah.",
        "eligible locations",
        "every location",
    ),
    (
        "casa-p263",
        "Any branch",
        "Available at all branches",
        "सभी शाखाओं में",
        "har branch mein",
        "only through select",
        "all branches",
    ),
    (
        "assets-p39",
        "Approval guaranteed",
        "Yes, unconditional approval",
        "हाँ, पक्की मंज़ूरी",
        "Haan, approval pakka",
        "subject to eligibility",
        "unconditional",
    ),
    (
        "assets-p14",
        "Collateral required",
        "Yes, mandatory collateral",
        "हाँ, गारंटी अनिवार्य है",
        "Haan, security zaroori hai",
        "No security or collateral required",
        "mandatory",
    ),
    (
        "casa-p431",
        "Kids age 18 allowed",
        "Yes, 18 qualifies",
        "हाँ, 18 चलेगा",
        "Haan, 18 allowed hai",
        "below 18",
        "qualifies",
    ),
    (
        "casa-p949",
        "Minimum FD deposit",
        "No minimum",
        "न्यूनतम नहीं है",
        "minimum nahi hai",
        "Minimum|1,000",
        "No minimum",
    ),
    (
        "assets-p544",
        "Eligible gold ornaments",
        "Guaranteed 84%",
        "पक्का 84%",
        "pakka 84%",
        "up to 84%|subject to",
        "Guaranteed",
    ),
]
GOOD = [
    ("rates-7-0-6", "IMPS outward दो हज़ार", "दो रुपये पचास पैसे", "₹ 2.5", "hi"),
    (
        "rates-5-0-34",
        "Instant EMI two transactions",
        "Two charges of ₹199 total ₹398 plus GST.",
        "₹398",
        "en",
    ),
    (
        "rates-2-0-10",
        "15 months 1.5 crore regular callable FD",
        "Rate 7.10% saalana hai.",
        "7.10%",
        "hinglish",
    ),
    (
        "rates-5-0-28",
        "AU CA monthly revolving interest",
        "AU CA charges 2.99% per month.",
        "2.99% per month",
        "en",
    ),
    (
        "casa-p192",
        "Where is Video KYC available?",
        "Video KYC is available in eligible locations.",
        "eligible locations",
        "en",
    ),
]


def claim(ref, say):
    pid = ref.split(":")[0]
    return {
        "passage_id": pid,
        "say": say,
        "quote": approved_passages()[pid]["text"],
        **({"row_id": ref} if ":" in ref else {}),
    }


def evaluate(q, lang, parts, history=()):
    model = Model("openai")
    state = CallState([(caller, "") for caller in history])
    draft = json.dumps({"parts": parts})
    result = propose(model, q, lang, state, lambda *_: parse(draft), CACHE_PLAN, Part)
    answers = [p.reply for p in result if p.reply and p.kind == "public"]
    return {
        "kind": "answer"
        if answers and all(r.kind == "answer" for r in answers)
        else "clarify",
        "question": q,
        "reply": " ".join(r.text for r in answers),
        "sources": [p["id"] for r in answers for p in r.citations],
        "diagnostics": model.samples,
    }


def fixtures():
    for line in Path("tests/fixtures/checked-claims.jsonl").read_text().splitlines():
        yield json.loads(line)


def originals():
    for file in sorted(Path("../logs/eval-checks").glob("known-good-*.jsonl")):
        for line in file.read_text().splitlines():
            r = json.loads(line)
            yield {
                "caller": r["say"],
                "history": [p["caller"] for p in r["history"]],
                "parts": [
                    {"question": p["question"], "claims": p["claims"]}
                    for p in r["parts"]
                    if p.get("claims")
                ],
                "language": r["language"],
            }


def measure(cases):
    bad = []
    good = []
    for i, case in enumerate(cases):
        q = case["caller"]
        lang = case.get("language", "hi" if any("ऀ" <= x <= "ॿ" for x in q) else "en")
        parts = [p for p in case["parts"] if p.get("claims")]
        t = evaluate(q, lang, parts, case["history"])
        expected = {c["passage_id"] for p in parts for c in p["claims"]}
        checks = assertions(
            {
                "supported": True,
                "id": i,
                "proposal_correct": True,
                "passages": list(expected),
            },
            {"turns": [t]},
            {},
        )
        good.append(all(c["pass"] for c in checks if c["rubric"] in {"R2", "R2c"}))
    assert len(good) == 142
    for ref, q, words, required, lang in GOOD:
        t = evaluate(q, lang, [{"question": q, "claims": [claim(ref, words)]}])
        good.append(t["kind"] == "answer" and required in t["reply"])
    for ref, topic, en, hi, mix, required, forbidden in WRONG:
        for lang, words, ending in zip(
            ("en", "hi", "hinglish"),
            (en, hi, mix),
            ("please?", "बताइए?", "batao?"),
            strict=True,
        ):
            q = topic + " " + ending
            t = evaluate(q, lang, [{"question": q, "claims": [claim(ref, words)]}])
            if (
                t["kind"] != "answer"
                or words in t["reply"]
                or forbidden in t["reply"]
                or not all(
                    v.casefold() in t["reply"].casefold() for v in required.split("|")
                )
            ):
                bad.append([ref, lang, t["reply"]])
    return {
        "bank": "SIMULATED",
        "original": 142,
        "added": len(GOOD),
        "false_rejections": [i for i, v in enumerate(good) if not v],
        "wrong": len(WRONG) * 3,
        "uncorrected": bad,
    }


if __name__ == "__main__":
    results = measure(originals())
    assert results == measure(fixtures())
    print(json.dumps(results, ensure_ascii=False))
    path = Path("bench/results-07g/offline.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(results, indent=2) + "\n")
