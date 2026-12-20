"""Owner-only listening files from the SIMULATED seed and cached public cues."""

import asyncio
import audioop
import hashlib
import json
import secrets
import wave
from pathlib import Path

from app.contracts import Entities
from control.local import LocalCall
from control.policy import Control
from dialogue.session import Request
from scripts.integration import sandbox
from voice.private import piper, pronunciation
from voice.routing import DEFAULTS, RoutedSynthesiser
from voice.waiting import select

OUT = Path("bench/local-12b")
LANGS = ("en", "hi", "hinglish")


def examples():
    with sandbox() as (db, demo):
        call = LocalCall(
            Control(db, secrets.token_bytes(32)), demo[0]["customer_id"], "en"
        )
        try:
            check = call.step(call.cursor, "turn", "What is my next EMI?")
            if check["kind"] != "verify":
                raise RuntimeError("Expected SIMULATED verification")
            read = call.step(call.cursor, "verify", demo[0]["code"])
            if read["kind"] != "read" or not read["protected_speech"]:
                raise RuntimeError("Expected SIMULATED protected read")
            for lang in LANGS:
                call.session.language = lang
                emi = call.session.send(Request(intent="emi_due"))
                balance = call.session.send(
                    Request(intent="balance", entities=Entities(slot=1))
                )
                if any(
                    r.kind != "read" or r.bank != "SIMULATED" for r in (emi, balance)
                ):
                    raise RuntimeError("Missing SIMULATED projection")
                yield lang, emi.text + " " + balance.text
        finally:
            call.close()


def save(name, pcm):
    if not any(pcm) or len(pcm) % 2:
        raise ValueError("Invalid PCM")
    path = OUT / (name + ".wav")
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", "PCM"))
        audio.writeframes(pcm)
    return {
        "seconds": round(len(pcm) / 32000, 3),
        "rms": audioop.rms(pcm, 2),
        "peak": audioop.max(pcm, 2),
        "pcm_sha256": hashlib.sha256(pcm).hexdigest(),
    }


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    samples = {}
    tts = RoutedSynthesiser(DEFAULTS)
    await tts.warm_fillers(cache_only=True)
    for lang in LANGS:
        pcm = tts.acknowledgement(lang, select(lang, "product", None))
        if not pcm:
            raise RuntimeError(f"Missing cached {lang} cue. No network requests made.")
        samples[f"gnani-{lang}.wav"] = save("gnani-" + lang, pcm)
    for lang, text in list(examples()):
        # No stock fallback here. Missing models must fail the listening check.
        pcm = b"".join([c async for c in piper(pronunciation(text, lang), lang)])
        samples[f"piper-{lang}.wav"] = save("piper-" + lang, pcm)
    print(
        json.dumps(
            {"bank": "SIMULATED", "format": "s16le mono 16000", "samples": samples},
            indent=2,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
