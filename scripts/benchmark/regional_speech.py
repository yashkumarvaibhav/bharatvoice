"""Offline synthetic recognition and first-turn routing. No model downloads."""

import asyncio
import hashlib
import json
import wave
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace

from app.languages import REGIONAL
from dialogue.indic.caller import canonical
from dialogue.languages import preference
from scripts.benchmark.indic_cases import BALANCE, BLOCK, TRANSFER
from scripts.speech_scores import distance, lines, normalise
from voice.offline import Stock
from voice.providers import Whisper
from voice.recognition import retry_reason

LOCAL = Path("bench/local-02d/12-speech")


def recorded(row):
    path = LOCAL / (row["id"] + ".wav")
    if (
        not row["synthetic"]
        or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]
    ):
        raise ValueError("Expected the original synthetic WAV")
    with wave.open(str(path), "rb") as f:
        if f.getparams()[:3] != (1, 2, 16000):
            raise ValueError("Expected mono PCM16 at 16 kHz")
        return f.readframes(f.getnframes())


def score(reference, heard, detected):
    words = normalise(reference)
    return {
        "heard": heard,
        "detected": detected,
        "words": len(words),
        "edits": distance(words, normalise(heard)),
        "first_language": preference(heard, "en", detected, True)[0],
    }


def route(text, language):
    # No translator or bank. Check only the deterministic regional intent.
    session = SimpleNamespace(labels=[], product_model=False)
    return canonical(text.casefold(), language, session, False)


async def assess():
    records = {r["id"]: r for r in lines(Path("bench/results-10a/speech.jsonl"))}
    model = Whisper()
    result = {}
    for lang in REGIONAL:
        row = records[lang]
        original = score(row["reference"], row["heard"], row["detected"])
        assert (original["edits"], original["words"]) == (row["edits"], row["words"])
        pcm = recorded(row)
        final = model.decode(pcm, True)
        result[lang] = {
            "wav_sha256": row["sha256"],
            "reference": row["reference"],
            "gnani_10a": original,
            "whisper": score(row["reference"], final.text, final.language),
        }
        if lang not in ("gu", "pa"):
            continue
        probes = result[lang]["synthetic_intents"] = {}
        for name, fixture in (
            ("balance", BALANCE),
            ("block", BLOCK),
            ("transfer", TRANSFER),
        ):
            ref = fixture[lang]
            pcm = b"".join([chunk async for chunk in Stock().speak(ref, lang)])
            final = model.decode(pcm, True)
            check = score(ref, final.text, final.language)
            expected = route(ref, lang)
            assert expected != "UNAVAILABLE"
            heard = route(final.text, lang)
            retry = retry_reason(final, len(pcm) // 3200)
            probes[name] = dict(
                reference=ref,
                pcm_sha256=hashlib.sha256(pcm).hexdigest(),
                **check,
                retry=retry,
                expected=expected,
                preselected_route=heard,
                preselected_match=not retry and heard == expected,
                auto_match=not retry
                and heard == expected
                and check["first_language"] == lang,
            )
    return {
        "bank": "SIMULATED",
        "synthetic": True,
        "recogniser": "faster-whisper " + version("faster-whisper") + " small CPU int8",
        "languages": result,
    }


if __name__ == "__main__":
    print(json.dumps(asyncio.run(assess()), ensure_ascii=False, indent=2))
