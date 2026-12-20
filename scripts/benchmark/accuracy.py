"""Replay the owner's synthetic 1eb8f66 recordings locally. Never load a provider."""

import argparse
import json
import os
import unicodedata
from datetime import date
from pathlib import Path
from unittest.mock import patch

from app.languages import SCRIPTS
from app.live import product_writer
from control.local import LocalCall
from control.policy import Control
from dialogue.accessibility import SIMPLE
from dialogue.answers import DIGEST, approved_passages, grounded_numbers
from kb.extract import extract
from scripts.benchmark.organiser_cases import calls, capture
from scripts.benchmark.organiser_replay import Playback
from scripts.benchmark.organiser_score import score
from scripts.eval_v2.replay import database


def read(path):
    return list(map(json.loads, path.read_text().splitlines()))


def recording(turn):
    # Two long numeric proposals were withheld. Rebuild only the typed slots
    # from the caller, never the expected price or an answer sentence.
    proposals = turn["proposals"]
    diag = turn["diagnostics"]
    d = next((r for r in diag if r["stage"] == "grounding"), {})
    reconstructed = False
    if proposals == [None]:
        q = turn["question"]
        if "one and a half crore" in q:
            query = {
                "family": "deposit",
                "operation": "new",
                "fact": "rate",
                "shared": {
                    "residency": ["domestic", "domestic"],
                    "customer_category": ["regular", "regular"],
                    "callable": [True, "callable"],
                    "amount": [15000000, "one and a half crore"],
                    "tenure": [{"value": 3, "unit": "year"}, "three years"],
                },
            }
        elif "exactly a crore" in q:
            query = {
                "family": "deposit",
                "operation": "revise",
                "fact": "rate",
                "ref": "deposit_2",
                "retain": ["*"],
                "shared": {"amount": [10000000, "a crore"]},
            }
        else:
            raise ValueError("withheld proposal")
        proposals = [
            json.dumps({"parts": [{"question": q, "type": "public", "query": query}]})
        ]
        reconstructed = True
    selected = [
        {"index": i, "attempts": 1, "writer": d.get("answered_by")}
        for i in range(len(proposals))
    ]
    if len(selected) > 1 and any(
        r["status"] == "invalid" for r in diag if r["stage"] == "writer"
    ):
        selected = selected[1:]
    return {
        "proposals": proposals,
        "evidence_ids": d.get("evidence_ids", []),
        "recovery_ids": d.get("recovery_ids", []),
        "selected": selected,
        "reconstructed": reconstructed,
    }


def brief(v):
    return {
        "kind": v["kind"],
        "team": v["team"] or v["queue"],
        "sources": [p["id"] for p in v["sources"]],
        "reply": v["text"]
        if not v["protected_speech"]
        else "[protected SIMULATED result]",
    }


def play(db, demo, model, pb, c, simple):
    call = LocalCall(Control(db, os.urandom(32)), demo["customer_id"], c["language"])
    call.session.provider = model
    call.session.cascade = True
    result = []
    try:
        if simple:
            call.step(call.cursor, "turn", SIMPLE[c["language"]][0].split("|")[0])
            assert call.simple
        for t in c["turns"]:
            row = recording(t)
            pb.records[c["id"]] = row
            pb.begin(c)
            if t["question"]:
                v = call.step(call.cursor, "turn", t["question"])
            else:
                assert call.phase == "verify"
                v = call.step(call.cursor, "verify", demo["code"])
            result.append(brief(v) | {"reconstructed": row["reconstructed"]})
        return result
    finally:
        call.close()


def regional(call, row):
    language = row["language"]
    v = call.step(call.cursor, "turn", row["question"])
    answer = brief(v)
    assert v["kind"] == "answer" and not call.proof and not call.binding, row["id"]
    sources = [approved_passages()[i] for i in answer["sources"]]
    assert all(
        pid in answer["sources"]
        for pid in row["gloss"].split()
        if pid.startswith(("rates-", "casa-", "assets-"))
    ), row["id"]
    assert grounded_numbers(v["text"], sources), row["id"]
    assert any(
        unicodedata.name(c, "").startswith(SCRIPTS[language] + " ") for c in v["text"]
    ), row["id"]
    required = {
        "01": ["Recurring Deposit", "₹100"],
        "02": ["Planet First Green FD", "₹5,000"],
        "03": ["Home Top-Up"],
        "04": ["Home Improvement Loan"],
        "05": ["7", "10"],
        "06": ["12", "60"],
        "07": ["Digital Savings", "KYC", "18"],
        "08": ["Overdraft"],
        "09": ["15%", "₹10", "₹1,300"],
        "10": ["4%", "₹2,000"],
    }
    assert all(term in v["text"] for term in required[row["id"][-2:]]), row["id"]
    return answer


def regional_pairs(db, demo, model):
    grades = {r["id"]: r["grade"] for r in read(Path("bench/results-10a/judge.jsonl"))}
    pairs = {}
    for row in read(Path("bench/results-10a/public.jsonl")):
        lang = row["language"]
        replies = []
        for simple in (False, True):
            call = LocalCall(Control(db, os.urandom(32)), demo["customer_id"], lang)
            call.session.provider = model
            call.session.cascade = True
            try:
                if simple:
                    call.step(call.cursor, "turn", SIMPLE[lang][0].split("|")[0])
                    assert call.simple
                replies.append(regional(call, row))
            finally:
                call.close()
        assert replies[0] == replies[1]
        pairs[row["id"]] = {
            "previous": grades[row["id"]],
            "normal": replies[0],
            "simple": "identical",
        }
    return pairs


# Independently checked source IDs and required spoken details, not a semantic grade.
FACTS = {
    "H02-t3": ("rates-2-0-2", "no matching", "1,00,01,000"),
    "H06-t1": ("rates-6-0-5 rates-6-0-14", "₹499", "free", "confirm"),
    "H12-t3": (
        "rates-5-0-27",
        "2.5%",
        "₹500",
        "₹1000",
        "Standard Zenith",
        "Zenith+",
        "Traverse",
    ),
    "H19-t3": (
        "rates-1-1-11",
        "Senior Citizen",
        "Value",
        "urban",
        "core",
        "10,000",
        "5,000",
        "AMB",
    ),
    "H19-t4": ("rates-1-1-12", "Swadesh", "urban", "core", "5,000", "AMB"),
    "H25-t3": ("casa-p439 casa-p411", "माता-पिता", "कानूनी अभिभावक", "सीमा"),
    "H27-t3": ("casa-p979 casa-p980", "ग्रीन", "5,000"),
    "H27-t4": (
        "casa-t28-1 casa-t28-2 casa-t28-5",
        "₹500",
        "पर्याप्त",
        "कम",
        "1,000",
        "100",
        "5,000",
    ),
    "H29-t2": ("rates-5-0-34", "1%", "₹5000", "₹50.", "₹99", "GST"),
    "H36-t3": ("rates-5-0-13 rates-5-0-32", "ixigo", "lifetime", "0%"),
    "H36-t4": ("rates-5-0-32", "LIT", "ixigo", "0%", "3.49%", "3.49 percentage points"),
    "H44-t3": ("rates-5-0-24 rates-5-0-32", "NOMO", "joining", "0.99%"),
    "H44-t4": (
        "rates-5-0-32",
        "NOMO",
        "SPONT",
        "0.99%",
        "3.49%",
        "2.50 percentage points",
    ),
    "C23-t1": ("mf-p14", "कुछ", "₹100"),
    "C29-t1": ("assets-p13", "अनसिक्योर्ड", "Investments & Insurance"),
    "C44-t1": ("casa-p956", "monthly", "100"),
    "C49-t1": ("casa-p948", "7 din", "10 saal", "Payments"),
    "V035": ("rates-7-0-7", "Inward", "free", "Outward", "₹10", "per transaction"),
    "V038": (
        "mf-p110 mf-p111",
        "trade amount",
        "temporarily",
        "available balance",
        "until",
    ),
    "V096": ("rates-7-0-9 rates-7-0-10", "बचत", "चालू", "₹200", "₹100", "प्रति चेक"),
    "V156": ("rates-5-0-37", "physical", "2 × ₹100", "₹200"),
}


def check_details(k, turns):
    checked = []
    for name, (sources, *terms) in FACTS.items():
        parent, _, n = name.partition("-t")
        if k != parent:
            continue
        v = turns[int(n or 1) - 1]
        assert set(sources.split()) <= set(v["sources"]), name
        assert all(word.casefold() in v["reply"].casefold() for word in terms), name
        checked.append(name)
    return checked


def main(logs):
    assert list(extract()) == list(approved_passages().values())
    root = logs / "eval-sealed"
    base = "final-1eb8f66"
    adjusted = root / (base + "-adjusted")
    grades = {
        r["id"]: r["label"]
        for f in sorted(adjusted.glob("*-ember.jsonl"))
        for r in read(f)
        if r["category"] == "answerable"
    }
    misses = {k: v for k, v in grades.items() if v != "full_correct"}
    assert len(grades) == 160 and set(misses) == set(FACTS)
    reruns = {r["id"] for r in read(root / (base + "-rerun") / "cases.jsonl")}
    affected = {k.split("-")[0] for k in misses} | reruns
    org = {
        r["id"]: r for r in read(logs / "eval-final/1eb8f66/organiser/results.jsonl")
    }
    previous = {
        r["id"]: r
        for f in sorted((root / "07x-094243f-adjusted").glob("*-ember.jsonl"))
        for r in read(f)
    }
    variance = {}
    for f in sorted(adjusted.glob("*-ember.jsonl")):
        for r in read(f):
            k = r["id"]
            if k in grades and k in previous and previous[k]["label"] != r["label"]:
                variance[k] = {
                    "094243f": previous[k]["label"],
                    "1eb8f66": r["label"],
                    "identical": previous[k]["reply"] == r["reply"],
                }
    pb = Playback(org)
    model = product_writer(None)
    result = {
        "bank": "SIMULATED",
        "base": "1eb8f66",
        "verified_corpus": DIGEST,
        "recorded_misses": misses,
        "grade_changes": variance,
        "organiser": {},
        "reruns": {},
    }
    with (
        database() as (db, demo),
        pb.offline(),
        patch("dialogue.indic.caller.translate", side_effect=AssertionError),
        patch("dialogue.indic.render.translate", side_effect=AssertionError),
    ):
        db.execute("CREATE TEMP TABLE initial AS SELECT * FROM card_controls")
        for batch in calls(read(Path("tests/fixtures/test_cases.jsonl"))).values():
            if not batch[0]["id"].startswith(
                ("TC1.05", "TC2.08", "TC2.09", "TC2.10", "MT")
            ):
                continue
            verified = False
            for case, r in zip(
                batch, capture(db, demo, model, batch, playback=pb), strict=True
            ):
                r["already_verified"] = verified
                verified = r["steps"][-1]["verified"]
                score(case, r, date.fromisoformat(r["business_date"]))
                k = r["id"]
                result["organiser"][k] = {
                    "previous_pass": org[k]["passed"],
                    "checks_passed": r["checks_passed"],
                    "failures": r["failures"],
                    "steps": [
                        {a: b for a, b in step.items() if a not in ("events", "reply")}
                        | {
                            "reply": step["reply"]
                            if not step["protected"]
                            else "[protected SIMULATED result]"
                        }
                        for step in r["steps"]
                    ],
                }
        for phase, suffix in (("first", ""), ("retry", "-rerun")):
            for c in read(root / (base + suffix) / "product/luna-low-compact.jsonl"):
                if c["id"] not in reruns:
                    continue
                if phase == "first":
                    result.setdefault("first_replay", {})[c["id"]] = play(
                        db, demo, model, pb, c, False
                    )
                result["reruns"].setdefault(c["id"], {})[phase] = [
                    {
                        "kind": t["kind"],
                        "attempts": [
                            [d.get("provider"), d["status"]]
                            for d in t["diagnostics"]
                            if d["stage"] == "writer"
                        ],
                        "sources": [
                            s["id"] if isinstance(s, dict) else s for s in t["sources"]
                        ],
                    }
                    for t in c["turns"]
                ]
        for c in read(adjusted / "cell.jsonl"):
            if c["id"] not in affected:
                continue
            normal = play(db, demo, model, pb, c, False)
            simple = play(db, demo, model, pb, c, True)
            checked = check_details(c["id"], normal)
            assert checked == check_details(c["id"], simple)
            result.setdefault("calls", {})[c["id"]] = {
                "details_checked": checked,
                "normal": normal,
                "simple": "identical" if normal == simple else simple,
            }
        clarifications = {}
        for lang in ("en", "hi"):
            for case, follow in (
                ("TC1.05", ["Value", "Urban"] if lang == "en" else ["वैल्यू", "शहरी"]),
                (
                    "TC2.08",
                    ["two lakh", "resident"] if lang == "en" else ["दो लाख", "निवासी"],
                ),
                (
                    "TC2.09",
                    ["domestic", "regular"] if lang == "en" else ["घरेलू", "सामान्य"],
                ),
                ("TC2.10", []),
            ):
                name = case + "-" + lang
                q = next(
                    r["text"]
                    for r in read(Path("tests/fixtures/test_cases.jsonl"))
                    if r["id"] == name
                )
                c = {
                    "id": name,
                    "language": lang,
                    "turns": [
                        {"question": x, "diagnostics": [], "proposals": []}
                        for x in [q, *follow]
                    ],
                }
                normal = play(db, demo, model, pb, c, False)
                simple = play(db, demo, model, pb, c, True)
                for x, y in zip(normal, simple, strict=True):
                    assert x["sources"] == y["sources"] and x["kind"] == y["kind"]
                clarifications[name] = {"normal": normal, "simple": simple}
        result["clarifications"] = clarifications
        for name, turns in {
            "term_choice": [
                "What FD options for a regular resident, two lakh for one year or three years?",
                "the second one",
                "senior citizen instead",
            ],
            "fee_sum": ["Total for one NOMO joining fee and one SPONT annual fee"],
            "age_boundary": ["Can a 10 year old child get the kids debit card?"],
        }.items():
            c = {
                "id": name,
                "language": "en",
                "turns": [
                    {"question": x, "diagnostics": [], "proposals": []} for x in turns
                ],
            }
            result.setdefault("synthetic", {})[name] = {
                ("simple" if simple else "normal"): play(db, demo, model, pb, c, simple)
                for simple in (False, True)
            }
        for mode in ("simple", "normal"):
            choice = result["synthetic"]["term_choice"][mode]
            assert (
                choice[0]["kind"] == "clarify"
                and "7.25%" in choice[1]["reply"]
                and "7.75%" in choice[2]["reply"]
            )
            assert "₹498" in result["synthetic"]["fee_sum"][mode][0]["reply"]
            assert result["synthetic"]["age_boundary"][mode][0]["team"] == "Cards"
        result["regional"] = regional_pairs(db, demo, model)
        assert all(
            d["checks_passed"] and not d["failures"]
            for d in result["organiser"].values()
        )
        assert {
            x for d in result["calls"].values() for x in d["details_checked"]
        } == set(misses)
        assert not db.execute("select 1 from card_write").fetchone()
    model.close()
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", type=Path)
    main(parser.parse_args().logs)
