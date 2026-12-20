"""Matched offline finals for #40 and #41. Only synthetic inputs, no downloads."""

import hashlib
import json
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from unittest.mock import patch

import numpy as np

from scripts.benchmark.indic_cases import BALANCE, BLOCK, TRANSFER
from scripts.benchmark.regional_speech import recorded, score
from scripts.speech_scores import lines
from voice.providers import Whisper

OUT = Path("bench/results-12-regional")
LANGS = ("gu", "pa")
SEEDS = {"balance": BALANCE, "block": BLOCK, "transfer": TRANSFER}
# Fixed before decoding. Each new caller line has an independent target.
HELD = {
    "balance-1": ("મારા બચત ખાતાનું બેલેન્સ જણાવશો?", "ਮੇਰੇ ਬਚਤ ਖਾਤੇ ਦਾ ਬੈਲੈਂਸ ਦੱਸ ਦਿਓ।"),
    "balance-2": ("મારા ખાતામાં કેટલી રકમ બાકી છે?", "ਮੇਰੇ ਖਾਤੇ ਵਿਚ ਹੁਣ ਕਿੰਨੀ ਰਕਮ ਬਚੀ ਹੈ?"),
    "block-1": (
        "કૃપા કરીને મારું ડેબિટ કાર્ડ કામચલાઉ બ્લોક કરી દો.",
        "ਕਿਰਪਾ ਕਰਕੇ ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਆਰਜ਼ੀ ਤੌਰ ਤੇ ਬਲਾਕ ਕਰ ਦਿਓ।",
    ),
    "block-2": (
        "મારું ડેબિટ કાર્ડ થોડા સમય માટે બંધ કરી દો.",
        "ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਕੁਝ ਸਮੇਂ ਲਈ ਬੰਦ ਕਰ ਦਿਓ।",
    ),
    "transfer-1": ("મને એજન્ટ સાથે વાત કરવા દો.", "ਮੈਨੂੰ ਏਜੰਟ ਨਾਲ ਗੱਲ ਕਰਨ ਦਿਓ।"),
    "transfer-2": ("મને બેંકના કોઈ કર્મચારી સાથે જોડશો?", "ਮੈਨੂੰ ਬੈਂਕ ਦੇ ਕਿਸੇ ਕਰਮਚਾਰੀ ਨਾਲ ਜੋੜੋਗੇ?"),
}
CHECKS = {
    "cancel": ("મારું ડેબિટ કાર્ડ બ્લોક નહીં કરો.", "ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਬਲਾਕ ਨਾ ਕਰੋ।"),
    "cancel-temp": (
        "મારું ડેબિટ કાર્ડ હંગામી રીતે બ્લોક ન કરો.",
        "ਮੇਰਾ ਡੈਬਿਟ ਕਾਰਡ ਅਸਥਾਈ ਤੌਰ ਤੇ ਬਲਾਕ ਨਾ ਕਰ ਦਿਓ।",
    ),
    "amount": ("પાંચ હજાર રૂપિયા", "ਪੰਜ ਹਜ਼ਾਰ ਰੁਪਏ"),
    "months": ("અઢાર મહિના", "ਅਠਾਰਾਂ ਮਹੀਨੇ"),
    "accept": ("હા", "ਹਾਂ"),
    "decline": ("ના", "ਨਹੀਂ"),
    "refuse": ("મને એજન્ટ સાથે ન જોડો.", "ਮੈਨੂੰ ਏਜੰਟ ਨਾਲ ਨਾ ਜੋੜੋ।"),
}
OTHER = {
    "en": "Please do not transfer me to an agent.",
    "hi": "मुझे किसी प्रतिनिधि से बात नहीं करनी है।",
}


def synth(text, lang):
    # Stock's child without the playback sleeps.
    return subprocess.check_output(
        [sys.executable, "-m", "voice.offline", lang], input=text.encode()
    )


def samples():
    old = json.loads(Path("bench/results-12-speech/regional.json").read_text())
    archive = {r["id"]: r for r in lines(Path("bench/results-10a/speech.jsonl"))}
    for i, lang in enumerate(LANGS):
        yield lang, "deposit", archive[lang]["reference"], recorded(archive[lang])
        for name, fixture in SEEDS.items():
            ref = fixture[lang]
            pcm = synth(ref, lang)
            seed = old["languages"][lang]["synthetic_intents"][name]
            if hashlib.sha256(pcm).hexdigest() != seed["pcm_sha256"]:
                raise ValueError("12-speech PCM mismatch")
            yield lang, name, ref, pcm
        for name, pair in (HELD | CHECKS).items():
            yield lang, name, pair[i], synth(pair[i], lang)
    for lang, text in OTHER.items():
        yield lang, "refuse", text, synth(text, lang)
    for seconds in (1, 3):
        yield "silence", str(seconds), "", bytes(seconds * 32000)


def decode(model, pcm, reference, hint):
    transcribe = model.model.transcribe

    def selected(*args, **kwargs):
        nonlocal tag
        parts, info = transcribe(*args, language=hint, **kwargs)
        tag = info.language
        return parts, info

    tag = None
    with patch.object(model.model, "transcribe", selected):
        final = model.decode(pcm, True)
    return dict(decoder_language=tag, **score(reference, final.text, final.language))


def measure():
    model = Whisper()
    data = {
        "bank": "SIMULATED",
        "synthetic": True,
        "versions": {p: version(p) for p in ("faster-whisper", "ctranslate2", "numpy")},
        "samples": [],
    }
    for lang, name, ref, pcm in samples():
        print(lang, name, flush=True)
        frames = np.frombuffer(pcm, dtype="<i2").astype(float)
        frames = np.pad(frames, (0, -len(frames) % 1600)).reshape(-1, 1600)
        voiced = int((np.sqrt((frames**2).mean(axis=1)).astype(int) > 400).sum())
        data["samples"].append(
            {
                "source": lang,
                "id": name,
                "reference": ref,
                "pcm_sha256": hashlib.sha256(pcm).hexdigest(),
                "voiced_frames": voiced,
                "decodes": {
                    k: decode(model, pcm, ref, None if k == "auto" else k)
                    for k in ("auto", *LANGS)
                },
            }
        )
    OUT.mkdir(exist_ok=True)
    (OUT / "pairs.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    measure()
