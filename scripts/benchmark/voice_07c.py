"""Local synthetic voice replay, no raw audio, no transcripts, no credentials in output."""

import argparse
import json
from unittest.mock import patch

from websockets.asyncio.client import connect

from app.live import app
from dialogue.public_cache import entries, render
from scripts.benchmark.fix1 import OUT, configure, usage
from scripts.benchmark.multilingual import development_headers
from scripts.benchmark.packing import DEV
from scripts.benchmark.product_voice import listen
from scripts.benchmark.products import matches, read
from scripts.callers import identify
from scripts.profile_04c import exchange, run
from scripts.speech_scores import stats
from voice.openai_speech import MiniSpeech

PLAN = {
    "en": ["assets-p9", "en-05", "rates-5-0-5", "en-01"],
    "hi": ["assets-p7", "hi-01", "casa-p190", "hi-07"],
    "hinglish": ["assets-p9", "hinglish-05", "rates-5-0-2", "hinglish-08"],
}


async def replay(port, ctx):
    report = ctx["report"]
    tts = app.state.engines[1]
    caller = MiniSpeech(capped=True, caller=True)
    dev = {r["id"]: r for r in read(DEV)}
    try:
        for index, (lang, ids) in enumerate(PLAN.items()):
            await tts.warm_public(lang)
            print("Warm", lang, len(tts.public_audio), flush=True)
            async with connect(
                f"ws://127.0.0.1:{port}/call", origin=f"http://127.0.0.1:{port}"
            ) as ws:
                await identify(ws, ctx["db"], ctx["demo"])
                await exchange(
                    ws,
                    {"action": "greet", "value": "mix" if lang == "hinglish" else lang},
                    [],
                )
                for key in ids:
                    if key in dev:
                        prompt = dev[key]["question"]
                        expected = dev[key]["passages"]
                    else:
                        _, forms, sources = entries()[key]
                        prompt = forms[index] + "?"
                        expected = [p["id"] for p in sources]
                    audio = b"".join(
                        [part async for part in caller.speak(prompt, lang)]
                    )
                    row = {"language": lang, "id": key}
                    report["rows"].append(row)
                    try:
                        view = await listen(ws, audio, row, drain=True)
                        ids_received = [p["id"] for p in view["sources"]]
                        row.update(
                            kind=view["kind"],
                            passages=ids_received,
                            expected_evidence=set(expected) <= set(ids_received),
                            exact_evidence=set(expected) == set(ids_received),
                            fact_check=matches(dev[key]["key_fact"], view["text"])
                            if key in dev
                            else view["text"] == render(key, lang).text,
                        )
                        print(row, flush=True)
                        if view["kind"] in {"verify", "confirm"}:
                            break
                    except Exception as exc:  # noqa: BLE001 - retain only the failure class
                        row["error"] = type(exc).__name__
                        break
    finally:
        await caller.close()
        report["warmed"] = len(tts.public_audio)
        report["writes"] = (
            ctx["db"].execute("SELECT count(*) FROM card_write").fetchone()[0]
        )


def summarise(data):
    assert len(data["profiles"]) == len(data["rows"])
    for row, profile in zip(data["rows"], data["profiles"], strict=True):
        row["cached"] = "public_audio" in profile
        row["manifest"] = "verified_cache" in profile
    for name in ("cached", "uncached"):
        rows = [r for r in data["rows"] if r["cached"] == (name == "cached")]
        data[name] = {
            "turns": len(rows),
            "expected": sum(r["expected_evidence"] for r in rows),
            "expected_audio_ms": stats(
                [r["first_ms"] for r in rows if r["expected_evidence"]]
            ),
        }
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true", required=True)
    parser.add_argument(
        "--name", choices=("speech", "rerun", "candidate"), default="speech"
    )
    args = parser.parse_args()
    path = OUT / (args.name + ".json")
    if path.exists():
        raise SystemExit("Already sampled")
    configure()
    with patch("dialogue.llm.headers", development_headers):
        try:
            run(path, replay, paid=True, timeout=720)
            data = summarise(json.loads(path.read_text()))
            path.write_text(json.dumps(data, indent=2) + "\n")
        finally:
            usage()
