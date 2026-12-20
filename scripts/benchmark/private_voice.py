"""Offline Linux measurements of synthetic SIMULATED reads. No saved audio."""

import asyncio
import json
import platform
import re
import resource
import subprocess
import sys
from statistics import median
from time import perf_counter

from voice.private import command, private_audio
from voice.timing import current

READS = {
    "en": "Your next monthly loan instalment of nine thousand one hundred and sixty four rupees is due on September the ninth.",
    "hi": "आपके खाते की अगली मासिक किस्त नौ हज़ार एक सौ चौंसठ रुपये की है और इसकी तारीख नौ सितंबर है।",
    "hinglish": "Aapke loan ki EMI ₹9,164 hai aur iski due date 9 September 2027 hai. Aapke savings account mein ₹9,46,213 hain.",
}


async def measure(language):
    text = READS[language]
    assert len(text.split()) == 20
    timer = {}
    current.set(timer)
    started = perf_counter()
    stream = private_audio(text, language)
    first = await anext(stream)
    first_ms = (perf_counter() - started) * 1000
    assert first and "piper" in timer
    async for _ in stream:
        pass
    # The only child so far in this fresh interpreter was the real synthesiser.
    peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    # Use empty stdin for a separate load-only probe. Live stderr stays disabled.
    probe = await asyncio.to_thread(
        subprocess.run,
        command(language),
        input=b"",
        capture_output=True,
        check=True,
        timeout=15,
    )
    load = re.search(rb"Loaded voice in ([0-9.]+) second", probe.stderr)
    return {
        "load_ms": round(float(load[1]) * 1000, 2),
        "peak_rss_mib": round(peak / 1024, 2),
        "first_pcm_ms": round(first_ms, 2),
    }


def report():
    results = {"bank": "SIMULATED", "machine": platform.machine(), "input_words": 20}
    for lang in READS:
        trials = [
            json.loads(
                subprocess.check_output(
                    [sys.executable, "-m", "scripts.benchmark.private_voice", lang],
                    timeout=45,
                )
            )
            for _ in range(3)
        ]
        results[lang] = {
            "trials": trials,
            "median": {key: median(row[key] for row in trials) for key in trials[0]},
        }
    return results


if __name__ == "__main__":
    print(
        json.dumps(
            asyncio.run(measure(sys.argv[1])) if len(sys.argv) > 1 else report(),
            indent=2,
        )
    )
