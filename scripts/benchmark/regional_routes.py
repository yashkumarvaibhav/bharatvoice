"""Offline replay of synthetic finals through SIMULATED speech and queue control."""

import json
import os
from itertools import chain

from app.languages import LANGUAGES, script_language
from app.live import spoken_turn
from control.local import LocalCall
from control.policy import Control
from scripts.benchmark.indic_cases import TRANSFER
from scripts.benchmark.regional_pairs import CHECKS, HELD, LANGS, OUT, SEEDS
from scripts.eval_v2.replay import database
from voice.providers import Transcript
from voice.recognition import retry_reason

EXPECTED = {
    "balance": "verify/balance",
    "block": "verify/debit_action/temporary_block",
    "transfer": "handoff/General",
    "amount": "5 thousand rupees",
    "months": "18 month",
    "cancel": "cancelled",
    "accept": "acknowledged/General",
    "decline": "clarify",
    "refuse": "clarify",
}
OFFER = {"accept", "decline", "refuse"}


def replay(db, demo, lang, name, final, frames):
    call = LocalCall(Control(db, os.urandom(32)), demo["customer_id"], lang)
    try:
        if name in OFFER:
            offer = call.speech(call.cursor, TRANSFER[lang])
            assert offer["kind"] == "handoff" and offer["team"] == "General"
        view = None
        if not frames:
            route = "silence"
        elif reason := retry_reason(
            final, frames, accepting=call.accepts_offer(final.text)
        ):
            route = "retry/" + reason
        else:
            if final.language in LANGUAGES:
                call.session.detected = final.language
            view = call.speech(call.cursor, spoken_turn(final.text) or "[redacted]")
            assert view["bank"] == "SIMULATED"
            route = view["kind"]
            if route == "verify" and (active := call.session.active):
                route += "/" + active.intent
                if active.action:
                    route += "/" + active.action
            if view["team"]:
                route += "/" + view["team"]
        transfers, receipts = db.execute(
            "SELECT count(*), count(receipt) FROM transfer WHERE call_id=%s",
            (call.ids["call_id"],),
        ).fetchone()
        bank = db.execute(
            "SELECT count(*) FROM audit_event WHERE call_id=%s AND event='bank_call'",
            (call.ids["call_id"],),
        ).fetchone()[0]
        # Do not persist any application reply, identifier or control state.
        pending = call.regional.numbers.pending
        return {
            "route": route,
            "language": call.session.language,
            "quantity_exact": pending == EXPECTED[name]
            if name in ("amount", "months")
            else None,
            "offer": bool(call.handoff.offer),
            "transfers": transfers,
            "receipts": receipts,
            "bank_calls": bank,
            "protected": bool(view and view["protected_speech"]),
        }
    finally:
        call.close()


def references():
    for i, lang in enumerate(LANGS):
        cases = {k: v[lang] for k, v in SEEDS.items()} | {
            k: v[i] for k, v in (HELD | CHECKS).items()
        }
        cases["bare-yes"] = cases["accept"]
        for name, text in cases.items():
            yield lang, lang, name, "reference", Transcript(text, lang, True), 1


def hypotheses(samples):
    for row in samples:
        if row["id"] == "deposit":
            continue  # An assistant statement, never a caller task.
        for lang in LANGS:
            for mode in ("auto", lang):
                d = row["decodes"][mode]
                final = Transcript(d["heard"], d["detected"], True)
                yield lang, row["source"], row["id"], mode, final, row["voiced_frames"]
                if row["id"] == "accept":
                    yield (
                        lang,
                        row["source"],
                        "bare-yes",
                        mode,
                        final,
                        row["voiced_frames"],
                    )


def run(cases):
    with database() as (db, demo):
        rows = []
        for lang, source, name, mode, final, frames in cases:
            result = replay(db, demo, lang, name, final, frames)
            rows.append(
                {
                    "selected": lang,
                    "source": source,
                    "id": name,
                    "mode": mode,
                    "script": script_language(final.text),
                    **result,
                }
            )
        return {
            "bank": "SIMULATED",
            "synthetic": True,
            "writes": db.execute("SELECT count(*) FROM card_write").fetchone()[0],
            "rows": rows,
        }


if __name__ == "__main__":
    samples = json.loads((OUT / "pairs.json").read_text())["samples"]
    data = run(chain(references(), hypotheses(samples)))
    (OUT / "routes.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    )
