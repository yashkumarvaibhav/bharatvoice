"""Small offline sensitivity check. No audio, transcript or customer data exported."""

import audioop
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from scripts.benchmark import save
from scripts.compare_04c import Experiment
from scripts.eval_v2.data import load
from scripts.eval_v2.replay import database
from scripts.speech_scores import compare
from voice.providers import Whisper


def alternate(row):
    lang = "en" if row["language"] == "en" else "hi"
    pcm = json.loads(
        subprocess.check_output(
            [
                sys.executable,
                "-c",
                "from voice.speak import render; import json,sys; print(json.dumps(render(sys.argv[1],sys.stdin.read())))",
                lang,
            ],
            input=row["text"],
            text=True,
        )
    )
    return audioop.ratecv(base64.b64decode(pcm["pcm"]), 2, 1, pcm["rate"], 16000, None)[
        0
    ]


def main():
    import numpy as np

    refs, _, _ = load(include_blind=False)
    selected = [
        r
        for lang in ("en", "hi", "hinglish")
        for r in [r for r in refs[:184] if r["language"] == lang][:4]
    ]
    engine = Whisper()
    runs = {}
    rng = np.random.default_rng(7)
    for r in selected:
        data = (
            Path("../logs/evidence-02b/tts-kajal-pcm") / (r["id"] + ".pcm")
        ).read_bytes()
        samples = np.frombuffer(data, dtype="<i2").astype(float)
        noise = rng.normal(size=len(samples))
        noisy = samples + noise * np.linalg.norm(samples) / np.linalg.norm(
            noise
        ) / np.sqrt(10)
        for mode, pcm in [
            ("clean", data),
            ("noise", np.clip(noisy, -32768, 32767).astype("<i2").tobytes()),
            ("espeak", alternate(r)),
        ]:
            result = engine.decode(pcm, True)
            runs.setdefault(mode, {})[r["id"]] = {
                "hypothesis": result.text,
                "detected": result.language,
                "sha256": hashlib.sha256(pcm).hexdigest(),
            }
        print(r["id"], flush=True)
    exp = Experiment(False)
    exp.arm = "cascade"
    output = []
    with database() as (db, demo):
        for mode, hyps in runs.items():
            rows = exp.cases(db, demo, selected, mode, hyps)
            for ref, row in zip(selected, rows, strict=True):
                assert row["id"] == ref["id"]
                hyp = hyps[row["id"]]
                output.append(
                    {
                        "id": ref["id"],
                        "language": ref["language"],
                        "condition": mode,
                        "sha256": hyp["sha256"],
                        "checks": row["checks"],
                        **compare(ref, hyp),
                    }
                )
    save("conditions.json", {"bank": "SIMULATED", "rows": output})


if __name__ == "__main__":
    main()
