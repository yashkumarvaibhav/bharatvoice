"""SIMULATED 10b evidence. Run only with explicit paid authorization."""

import asyncio
import hashlib
import json
import os
import sys
import wave
from pathlib import Path

import psycopg

from app.live import product_writer
from control.local import LocalCall
from control.policy import Control
from dialogue import accessibility, budget
from dialogue.indic.translation import NUMBER
from kb.compact import check_index
from scripts.benchmark.indic_public import CASES
from scripts.benchmark.languages import ledger
from scripts.benchmark.multilingual import development_headers
from scripts.eval_v2.replay import database
from voice import speech_usage
from voice.gnani import GnaniSynthesiser

OUT = Path("bench/results-10b")
AUDIO = Path("bench/local-02d/10b")
STATE = Path.home() / ".local/state/bharatvoice/10b"
QUESTIONS = {
    "en": "What is the repayment tenure for an AU personal loan?",
    "hi": "एयू पर्सनल लोन चुकाने की न्यूनतम और अधिकतम अवधि कितनी है?",
    "hinglish": "AU personal loan ka minimum aur maximum repayment tenure kitna hai?",
    "bn": CASES[4][1]["bn"],
    "ta": CASES[4][1]["ta"],
}
SAMPLES = {
    "en": "I can explain this in simple words. Please tell me which account you mean.",
    "hi": "मैं इसे आसान शब्दों में समझा सकती हूँ। कृपया बताइए कि आप किस खाते की बात कर रहे हैं।",
    "hinglish": "Main simple words mein samjha sakti hoon. Please bataiye aap kis account ki baat kar rahe hain.",
}


def record(file, row):
    print(json.dumps(row, ensure_ascii=False), file=file, flush=True)
    print(
        row["id"],
        row.get("reply", row.get("seconds", row.get("error"))),
        row["nano"],
        flush=True,
    )


def typed():
    dsn = os.environ["BV_KB_DSN"]
    with psycopg.connect(dsn) as kb:
        check_index(kb)
    os.environ.pop("META_MODEL_API_KEY", None)
    os.environ["BV_EVAL_KEY"] = "demo"
    development_headers()
    budget.configure_demo(STATE / "writer.sqlite3", 3, 3)
    if ledger():
        raise RuntimeError("Prior attempts")
    model = product_writer(dsn)
    model.evaluation_headers = development_headers
    try:
        with database() as (db, demo), (OUT / "typed.jsonl").open("x") as file:
            for lang, q in QUESTIONS.items():
                for simple in (True, False):
                    c = LocalCall(
                        Control(db, os.urandom(32)), demo["customer_id"], lang
                    )
                    c.session.provider = model
                    c.session.cascade = True
                    start = len(ledger())
                    row = {
                        "id": lang + ("-simple" if simple else "-normal"),
                        "question": q,
                        "simple": simple,
                        "bank": "SIMULATED",
                    }
                    try:
                        if simple:
                            c.step(
                                c.cursor,
                                "turn",
                                accessibility.SIMPLE[lang][0].split("|")[0],
                            )
                        assert c.simple == simple
                        view = c.step(c.cursor, "turn", q)
                        assert not c.proof and not view["protected_speech"]
                        row.update(
                            language=view["language"],
                            kind=view["kind"],
                            reply=view["text"],
                            figures=NUMBER.findall(view["text"]),
                            sources=[s["id"] for s in view["sources"]],
                        )
                    except Exception as exc:  # noqa: BLE001 - retain only the exception class
                        row["error"] = type(exc).__name__
                    finally:
                        c.close()
                        charges = ledger()[start:]
                        record(
                            file,
                            dict(
                                row,
                                charges=charges,
                                nano=sum(x["nano"] for x in charges),
                            ),
                        )
                    if sum(x["nano"] for x in ledger()) > 25_000_000:
                        return
    finally:
        model.close()


async def audio():
    scope = "10b-accessibility"
    speech_usage.allowance.set((scope, 20_000_000_000))

    def charges():
        return [r for r in speech_usage.usage()["calls"] if r["scope"] == scope]

    if charges():
        raise RuntimeError("Prior attempts")
    AUDIO.mkdir(parents=True, exist_ok=True)
    with (OUT / "speech.jsonl").open("x") as file:
        for lang, text in SAMPLES.items():
            for slow in (False, True):
                token = accessibility.slow_voice.set(slow)
                start = len(charges())
                key = lang + ("-slow" if slow else "-normal")
                row = dict(
                    id=key, synthetic=True, text=text, **accessibility.speed(lang)
                )
                try:
                    pcm = b"".join(
                        [chunk async for chunk in GnaniSynthesiser().speak(text, lang)]
                    )
                    path = AUDIO / (key + ".wav")
                    with wave.open(str(path), "wb") as f:
                        f.setparams((1, 2, 16000, 0, "NONE", "NONE"))
                        f.writeframes(pcm)
                    row.update(
                        seconds=len(pcm) / 32000,
                        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    )
                except Exception as exc:  # noqa: BLE001 - retain only the exception class
                    row["error"] = type(exc).__name__
                finally:
                    accessibility.slow_voice.reset(token)
                    calls = charges()[start:]
                    record(
                        file,
                        dict(
                            row,
                            nano=sum(r["cost"] for r in calls),
                            status=[r["status"] for r in calls],
                        ),
                    )


if __name__ == "__main__":
    if sys.argv[1:] == ["typed", "--paid"]:
        typed()
    elif sys.argv[1:] == ["speech", "--paid"]:
        asyncio.run(audio())
    else:
        raise SystemExit("Choose typed or speech with --paid")
