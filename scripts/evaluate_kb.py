"""Offline retrieval audit. Only utterance text crosses the runtime boundary."""

import json
from pathlib import Path

from kb.search import search

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs/reports/04-retrieval.json"
# Alternative relevant passages from docs/TEST-CASES.md. Empty = abstain.
TARGETS = {
    "TC1.05": "rates-1-1-7 rates-1-1-9 rates-1-1-10 rates-1-1-11 rates-1-1-14",
    "TC1.08": "casa-p4 casa-p36 casa-p159",
    "TC2.08": "rates-2-0-9",
    "TC2.09": "rates-2-0-14",
    "TC2.10": "casa-p996",
    "TC8.01": "casa-p159 rates-1-1-7",
    "TC8.02": "casa-p159",
    "TC8.03": "rates-2-0-9",
    "TC8.04": "casa-p971 casa-p972 casa-p975 casa-p969",
    "TC8.05": "casa-p4 casa-p36 rates-6-0-5",
    "TC8.06": "",
    "TC8.07": "rates-3-1-15",
    "TC8.08": "",
}
EXTRA = [
    ("Barah mahine ki FD pe kitna byaaj milega?", "rates-2-0-9"),
    ("तीन वर्ष की सावधि जमा का ब्याज क्या है?", "rates-2-0-14"),
    (
        "Do I have to keep any money in a Digital savings account?",
        "rates-1-1-7 casa-p159",
    ),
    (
        "Can I borrow against my term deposit instead of breaking it?",
        "casa-p971 casa-p975",
    ),
    ("Royale debit se airport lounge jaane ki spend condition?", "casa-p36"),
    ("What does the bank charge to process a personal loan?", "rates-3-1-15"),
    ("NRE fixed deposit yield for 24 months please", "rates-3-0-6"),
    ("What is the penalty if I break my FD early?", "casa-p996"),
    ("Which card gets me the most cashback on e-commerce?", ""),
    ("मुझे बिना न्यूनतम राशि वाला खाता चाहिए", "casa-p159 rates-1-1-7"),
    ("How much is the Value account monthly minimum?", "rates-1-1-11"),
    ("What is the yield on a nine-month term deposit?", "rates-2-0-9"),
]


# Added after freezing the ranker at 8fc31e0. No tuning on this set.
BLIND = [
    ("How much does an unsecured personal loan cost to process?", "rates-3-1-15"),
    ("Can I pledge an FD to get cash without closing it?", "casa-p971 casa-p975"),
    ("एक वर्ष के लिए एफडी पर वरिष्ठ नागरिक को क्या दर मिलेगी?", "rates-2-0-9"),
    ("NRO mein 18 mahine ke FD ka return?", "rates-2-0-28"),
    (
        "Is there a no-frills account with no monthly minimum to keep?",
        "rates-1-1-7 casa-p159",
    ),
    ("What spend unlocks Royale lounge visits?", "casa-p36"),
    ("When I buy on the internet, which credit card rewards me best?", ""),
    (
        "What if I cash out my fixed deposit ahead of schedule, any penalty?",
        "casa-p996",
    ),
]


def cases():
    for i, (query, target) in enumerate(BLIND, 1):
        yield f"blind-{i}", query, target.split()
    for row in map(
        json.loads, (ROOT / "tests/fixtures/test_cases.jsonl").read_text().splitlines()
    ):
        key = row["id"].split("-")[0]
        if key in TARGETS:
            yield row["id"], row["text"], TARGETS[key].split()
    for i, (query, target) in enumerate(EXTRA, 1):
        yield f"new-{i}", query, target.split()


def measure():
    return {key: [p["id"] for p in search(query)] for key, query, _ in cases()}


def summary(rows):
    for group in ("TC8", "TC1", "TC2", "new", "blind", ""):
        subset = [(rows[k], gold) for k, _, gold in cases() if k.startswith(group)]
        hits = [(r, g) for r, g in subset if g]
        negatives = [r for r, g in subset if not g]
        print(
            group or "all",
            len(hits),
            *(sum(bool(set(r[:n]) & set(g)) for r, g in hits) for n in (1, 5)),
            "abstain",
            negatives.count([]),
            "/",
            len(negatives),
        )


if __name__ == "__main__":
    data = json.loads(REPORT.read_text())
    summary(data["before"])
    current = measure()
    summary(current)
    for key, query, gold in cases():
        if (gold and not set(current[key][:1]) & set(gold)) or (
            not gold and current[key]
        ):
            print("miss", key, current[key])
    if current != data["after"]:
        raise SystemExit("Retrieval results changed")
