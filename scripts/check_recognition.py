"""Check the synthetic English interruption only. Never accept microphone input."""

import base64
import json
import subprocess
import sys
from pathlib import Path

from voice.speak import render


def check():
    model = "/usr/share/pocketsphinx/model/en-us"
    audio = render("caller-en")
    # Provide trailing silence for endpointing. Consume decoder output only in RAM.
    filters = (
        "aresample=16000,apad=pad_dur=2,"
        f"asr=hmm={model}/en-us:dict={model}/cmudict-en-us.dict:lm={model}/en-us.lm.bin,"
        "ametadata=mode=print:key=lavfi.asr.text:file=-"
    )
    result = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "s16le",
            "-ar",
            str(audio["rate"]),
            "-ac",
            "1",
            "-i",
            "pipe:0",
            "-af",
            filters,
            "-f",
            "null",
            "-",
        ],
        input=base64.b64decode(audio["pcm"]),
        capture_output=True,
        check=True,
    )
    words = (
        b" ".join(
            line.split(b"=", 1)[1]
            for line in result.stdout.splitlines()
            if line.startswith(b"lavfi.asr.text=")
        )
        .lower()
        .split()
    )
    return {
        "provider": "FFmpeg ASR / PocketSphinx en-us",
        "fixture": "caller-en",
        "attempts": 1,
        "nonempty": bool(words),
        "target_language_matched": b"hindi" in words,
        "exact": words == b"wait please switch to hindi".split(),
    }


if __name__ == "__main__":
    try:
        outcome = check()
    except (OSError, subprocess.CalledProcessError, RuntimeError):
        sys.exit("Blocked. Check eSpeak NG, FFmpeg ASR and PocketSphinx en-us.")
    Path("docs/reports/02-recognition.json").write_text(
        json.dumps(outcome, indent=2) + "\n"
    )
