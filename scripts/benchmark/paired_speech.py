"""Synthetic offline listening set. No public providers, credentials or caller audio."""

import asyncio
import audioop
import hashlib
import json
import platform
import subprocess
import wave
from statistics import median
from time import perf_counter

from dialogue import accessibility
from scripts.benchmark.regional_speech import LOCAL, recorded
from scripts.benchmark.voice_samples import examples
from scripts.speech_scores import lines
from voice.install_piper import FILES, RELEASE, directory
from voice.offline import speech_hint
from voice.private import Standby, private_audio, pronunciation
from voice.tempo import tempo
from voice.timing import current

LEAD = 2
PHRASES = {
    "fd": "18 mahine ki FD?",
    "emi": "Aapki EMI har mahine ₹9,164 hai.",
}


def sample(name, pcm):
    if len(pcm) % 2 or not audioop.rms(pcm, 2):
        raise ValueError("Expected non-silent PCM16")
    with wave.open(str(LOCAL / (name + ".wav")), "wb") as out:
        out.setparams((1, 2, 16000, 0, "NONE", "PCM"))
        out.writeframes(pcm)
    return {
        "file": name + ".wav",
        "seconds": round(len(pcm) / 32000, 4),
        "pcm_sha256": hashlib.sha256(pcm).hexdigest(),
    }


def public():
    rows = {r["id"]: r for r in lines(LOCAL.parents[1] / "results-10b/speech.jsonl")}
    normal, slow = (rows["hinglish-" + mode] for mode in ("normal", "slow"))
    assert normal["text"] == slow["text"]
    pcm, old = recorded(normal), recorded(slow)
    with tempo(slow["speed"]) as convert:
        if convert is None:
            raise RuntimeError("Missing libsonic0")
        parts = [convert(pcm[i : i + 3200]) for i in range(0, len(pcm), 3200)]
        parts.append(convert())
    return {
        "source": "10b synthetic Gnani Hinglish",
        "normal_s": len(pcm) / 32000,
        "provider_slow_s": len(old) / 32000,
        "speed": slow["speed"],
        "local_slow": sample("hinglish-sonic", b"".join(parts)),
    }


def phonemes(text):
    root = directory()
    result = subprocess.run(
        [
            root / "piper_phonemize",
            "-l",
            "hi",
            "--espeak_data",
            root / "espeak-ng-data",
        ],
        input=text + "\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=10,
    )
    return "".join(json.loads(result.stdout)["phonemes"])


async def render(name, lang, text, warm=False, slow=False):
    timer = {}
    token = current.set(timer)
    speed = accessibility.slow_voice.set(slow)
    try:
        async with asyncio.TaskGroup() as tasks:
            standby = Standby(tasks)
            try:
                start = perf_counter()
                if warm:
                    await standby.prepare(lang)
                    await asyncio.sleep(LEAD)
                ready = perf_counter()
                audio = private_audio(text, lang, standby)
                first = await anext(audio)
                first_ms = 1000 * (perf_counter() - ready)
                assert first and "piper" in timer and "stock" not in timer
                assert ("piper_prestarted" in timer) == warm
                pcm = first + b"".join([c async for c in audio])
                return {
                    "lead_ms": round(1000 * (ready - start), 2),
                    "first_pcm_ms": round(first_ms, 2),
                    **sample(name, pcm),
                }
            finally:
                await standby.close()
    finally:
        accessibility.slow_voice.reset(speed)
        current.reset(token)


async def run():
    for name, digest in FILES.items():
        with (directory() / name).open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == digest
    reads = list(examples())
    report = {
        "bank": "SIMULATED",
        "synthetic": True,
        "machine": platform.machine(),
        "python": platform.python_version(),
        "piper": RELEASE,
        "format": "mono PCM16 16000",
        "public": public(),
        "protected": {},
        "hinglish_phrases": {},
    }
    for lang, text in reads:
        trials = {"cold": [], "warm": [], "slow_cold": []}
        for i in range(3):
            order = list(trials)
            for mode in order[i:] + order[:i]:
                trials[mode].append(
                    await render(
                        f"{lang}-{mode}-{i + 1}",
                        lang,
                        text,
                        warm=mode == "warm",
                        slow=mode == "slow_cold",
                    )
                )
        report["protected"][lang] = {
            "text": text,
            "pronunciation": pronunciation(text, lang),
            "trials": trials,
            "median": {
                mode: {
                    k: median(r[k] for r in rows) for k in ("first_pcm_ms", "seconds")
                }
                for mode, rows in trials.items()
            },
        }
    for key, text in PHRASES.items():
        lang = "hinglish"
        after = pronunciation(text, lang)
        before = after.replace("महीने", "mahine")
        report["hinglish_phrases"][key] = {
            "text": text,
            "public_hint": speech_hint(text, lang),
            "pronunciation": after,
            "before": phonemes(before),
            "after": phonemes(after),
            "normal": await render(key + "-normal", lang, text),
            "slow": await render(key + "-slow", lang, text, slow=True),
        }
    return report


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), ensure_ascii=False, indent=2))
