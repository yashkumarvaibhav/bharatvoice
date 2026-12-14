"""Replay SIMULATED user turns. Labels never enter Session or the capture adapter."""

import re
from datetime import date

from app.contracts import result
from app.live import spoken_turn
from dialogue.session import Session
from kb.search import topic


def capture(refs, hypotheses):
    by_id = {h["id"]: h for h in hypotheses}
    sessions = {}
    outcomes = {}
    for ref in refs:
        key = ref["id"]
        if key not in by_id:
            continue
        h = by_id[key]
        # Only the multi-turn appendix shares state, within each language.
        group = key.split(".")[0]
        sequence = (group, ref["language"]) if group in {"MTA", "MTC", "MTE"} else key
        if sequence not in sessions:
            proposals = []

            def submit(request, sink=proposals):
                sink.append(request)
                return result(
                    "CANCELLED" if request.intent == "cancel" else "DENIED_UNVERIFIED"
                )

            sessions[sequence] = Session(submit, today=date(2026, 12, 14)), proposals
        session, proposals = sessions[sequence]
        session.language = (
            h["detected"] if h["detected"] in {"en", "hi", "hinglish"} else "en"
        )
        proposals.clear()
        q = spoken_turn(h["hypothesis"])
        reply = session.turn(q)
        req = proposals[-1] if proposals else None
        intent = None
        if req:
            intent = req.action or req.intent
            if intent == "cancel":
                intent = "pause_block"
        elif session.card:
            intent = session.duration or "block"
        elif reply.reason == "Human requested":
            intent = "human"
        elif reply.queue == "Card Disputes":
            intent = "card_dispute"
        elif reply.queue == "Payment Disputes":
            intent = "unknown_debit"
        elif reply.kind == "answer":
            kind = topic(q)
            intent = {
                "zero": "zero_balance",
                "salary": "salary_fit",
                "loan": "personal_terms",
                "profile": "profile_rate",
                "lounge": "lounge_fit",
                "penalty": "fd_penalty",
            }.get(kind, kind)
        outcomes[key] = {
            "intent": intent,
            "last4": req.entities.last4 if req else session.target,
            "above": req.entities.above if req else None,
            "action": req.action if req else None,
            "cancelled": reply.kind == "cancelled",
        }
    return outcomes


def critical(ref, out, words):
    expected = ref["entities"]
    intent = ref["intent"]
    checks = {"intent": out["intent"] == intent}
    if "last4" in expected:
        checks["last4"] = out["last4"] == expected["last4"]
        if intent == "cc_target":
            checks["card_ending"] = checks["last4"]
    amount = next(
        (expected[k] for k in ("amount", "above", "approx", "salary") if k in expected),
        None,
    )
    if amount:
        # Fixed handlers have only a typed strict transaction threshold.
        checks["amount"] = "above" in expected and str(out["above"]) == amount
    polarity = None
    if expected.get("cancel") == "true":
        polarity = out["cancelled"]
    elif "replaced" in expected:
        polarity = checks["last4"] and out["last4"] != expected["replaced"]
    elif expected.get("permanent") == "false":
        polarity = (
            out["intent"] == "temporary_block" and out["action"] != "permanent_block"
        )
    elif expected.get("write") == "false" or expected.get("pay") == "false":
        polarity = not out["action"] and checks["intent"]
    if polarity is not None:
        checks["negation_correction"] = polarity
    checks["joint"] = all(checks.values())
    # Separately count transcript survival. Never credit this as a Session extraction.
    if "last4" in expected:
        endings = [x for x in words if re.fullmatch("[0-9]{4}", x)]
        checks["heard_last4"] = bool(endings) and endings[-1] == expected["last4"]
    if amount:
        values = {w for w in words if w.isdecimal()}
        for i, w in enumerate(words[1:], 1):
            if words[i - 1].isdecimal() and w in {
                "lakh",
                "lakhs",
                "लाख",
                "thousand",
                "हजार",
            }:
                values.add(
                    str(
                        int(words[i - 1])
                        * (100000 if w in {"lakh", "lakhs", "लाख"} else 1000)
                    )
                )
        checks["heard_amount"] = amount in values
    return checks
