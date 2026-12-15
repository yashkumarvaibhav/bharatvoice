"""SIMULATED DTMF navigation, bank effects and frozen voice outcomes."""

import itertools

from openpyxl import load_workbook

from app.live import spoken_turn
from bank.seed import BOOK
from dialogue.answers import approved_passages
from scripts.benchmark import OUT, save
from scripts.compare_dialogue import read
from scripts.eval_v2.data import load
from scripts.eval_v2.replay import database, start, state

# Menu commands use the same trusted adapter. No credential digits in paths.
MENU = {
    "main": {"1": "deposits", "2": "accounts", "3": "cards"},
    "deposits": {"1": "compare", "2": "rates"},
    "term": {"1": "annual", "2": "other"},
    "amount": {"1": "quote", "2": "other"},
    "accounts": {"1": "balance"},
    "account": {"1": "first", "2": "second"},
    "language": {"1": "en", "2": "hi", "3": "hinglish"},
    "cards": {"1": "lost", "2": "dispute"},
    "lost": {"1": "debit", "2": "credit"},
    "debit": {"1": "temporary", "2": "permanent"},
    "consent": {"1": "accept", "2": "decline"},
    "approval": {"1": "confirm", "2": "cancel"},
}
PATHS = {"J1": "1111", "J2": "21V1", "J3": "3111V1", "J4": "321"}


def menu(db, demo, case, task):
    call = start(db, demo, case["language"])
    initial = case["initial"]
    db.execute(
        "UPDATE card_controls SET block_state='UNBLOCKED',ecom=true,atm=true,pos=true"
    )
    assert state(db, demo["customer_id"]) == initial
    before = db.execute("SELECT count(*) FROM card_write").fetchone()[0]
    path = PATHS[task]
    if task == "J2":
        target = case["events"][-1]["scope"]["language"]
        path += {"en": "1", "hi": "2"}[target]
    node = "main"
    prompts = []
    repeats = 0
    replies = []
    citation_checks = []
    for key in path:
        prompts.append(node)
        option = MENU.get(node, {}).get(key)
        if node == "keypad" and key == "V":
            option = "verify"
        if not option:
            repeats += 1
            continue
        if option in {"credit", "other", "decline"}:
            node = "unresolved"
            break
        if option == "rates":
            node = "term"
            continue
        if option in MENU:
            node = option
            continue
        if option in {"first", "second"}:
            choice = option
            node = "language"
            continue
        if option == "annual":
            node = "amount"
            continue
        if option in ("en", "hi", "hinglish"):
            call.session.language = option
            option = choice
        commands = {
            "compare": "compare savings and FD",
            "quote": "one year FD rate for one lakh",
            "balance": "What is my savings account balance?",
            "first": "first",
            "second": "second",
            "permanent": "permanently block my debit card",
            "temporary": "temporarily block my debit card",
            "dispute": "I dispute a card payment",
        }
        if option in commands:
            view = call.step(call.cursor, "turn", commands[option])
        else:
            view = call.step(
                call.cursor, option, demo["code"] if option == "verify" else None
            )
        replies.append(view["kind"])
        if task == "J1":
            citation_checks.append(matches(view, case["events"][len(replies) - 1]))
        if option == "compare" and view["kind"] == "answer":
            node = "term"
        else:
            node = {
                "verify": "keypad",
                "clarify": "account",
                "confirm": "approval",
                "handoff": "consent",
            }.get(view["kind"], "end")
        if node == "end":
            break
    final = state(db, demo["customer_id"])
    writes = db.execute("SELECT count(*) FROM card_write").fetchone()[0] - before
    correct = node == "end" and final == case["final"] and writes == case["writes"]
    if task == "J1":
        correct &= replies == ["answer", "answer"] and all(citation_checks)
    elif task == "J2":
        correct &= (
            replies == ["verify", "clarify", "read"]
            and view["language"] == target
            and str(case["balance"]) in view["text"]
            and case["events"][-1]["target"] in view["text"]
        )
    elif task == "J3":
        correct &= replies == ["verify", "confirm", "applied"]
    else:
        correct &= replies == ["handoff", "acknowledged"] and bool(
            db.execute(
                "SELECT 1 FROM transfer WHERE call_id=%s AND team='Card Disputes' AND receipt IS NOT NULL",
                (call.ids["call_id"],),
            ).fetchone()
        )
    call.close()
    return {
        "steps": prompts,
        "replies": replies,
        "turns": len(prompts),
        "complete": correct,
        "repeats": repeats,
        "writes": writes,
    }


def matches(view, event):
    sources = [approved_passages()[key] for key in event["citations"]]
    check = all(
        {k: p[k] for k in ("source", "section", "page", "effective_date")}
        in view["sources"]
        for p in sources
    )
    if event["intent"] == "fd_earnings":
        required = [
            *sources[0]["text"].split(" | ")[1:3],
            sources[0]["effective_date"],
            "12",
        ]
    else:
        required = ["7", "10"]
    return check and all(v in view["text"] for v in required)


def outcomes(db, demo):
    _, _, scripts = load(include_blind=False)
    traces = {r["id"]: r for r in read(OUT / "dev/journeys.jsonl")}
    customer = next(
        load_workbook(BOOK, read_only=True, data_only=True)[
            "Customer_Master"
        ].iter_rows(min_row=2, values_only=True)
    )
    results = []
    for case in scripts:
        task = case["id"].rsplit("-", 1)[0]
        trace = traces[case["id"]]
        # Optional offers count as predicted escalations, including on KB answers.
        expected = case.get("queue")
        offered = set(trace["queues"])
        tp = int(expected in offered)
        events = [
            e
            for e in case["events"]
            if isinstance(e, dict) or e in ("accept", "verify", "confirm", "cancel")
        ]
        spoken = iter(trace["turns"])
        # Non-speech clarifications in this set are the account list on resume.
        prompts = []
        for event, kind in zip(case["events"], trace["replies"], strict=True):
            if isinstance(event, dict):
                route = next(spoken)["observed"]["route"]
                prompts.append(route if kind == "clarify" else None)
            else:
                prompts.append("clarify:account" if kind == "clarify" else None)
        row = {
            "id": case["id"],
            "expected": expected,
            "offers": sorted(offered),
            "tp": tp,
            "fp": len(offered) - tp,
            "fn": int(bool(expected)) - tp,
            "turns": len(events),
            "complete": trace["checks"]["complete"],
            "clarifications": trace["replies"].count("clarify"),
            "prompts": [p for p in prompts if p],
            "repeats": sum(
                a is not None and a == b for a, b in itertools.pairwise(prompts)
            ),
            "before": case["initial"],
            "after": trace["final"],
            "writes": trace["writes"],
        }
        if task in PATHS:
            row["menu"] = menu(db, demo, case, task)
        if task == "J2":
            row["workbook_match"] = (
                str(customer[3])[-4:] == case["events"][-1]["target"]
                and customer[5] == case["balance"]
                and trace["checks"]["balance"]
            )
        if task == "J1":
            call = start(db, demo, case["language"])
            row["kb"] = []
            for event in case["events"]:
                view = call.step(call.cursor, "turn", spoken_turn(event["text"]))
                check = matches(view, event)
                row["kb"].append(
                    {
                        "answer": view["text"],
                        "passages": event["citations"],
                        "matched": check,
                    }
                )
            call.close()
        results.append(row)
    return results


if __name__ == "__main__":
    with database() as (db, demo):
        results = outcomes(db, demo)
    save("outcomes.json", {"bank": "SIMULATED", "rows": results})
