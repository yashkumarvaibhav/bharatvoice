"""Run from the checkout root with python -m scripts.bench_speech."""

import asyncio
import json
import time
from pathlib import Path

from voice.cloud import Transcribe, session
from voice.providers import Whisper

FIXTURES = Path("tests/fixtures/test_cases.jsonl")


def fixtures():
    return [json.loads(line) for line in FIXTURES.read_text().splitlines()]


async def measure(engine, pcm):
    t = time.monotonic()
    first = None
    end = None

    async def frames():
        nonlocal end
        for i in range(0, len(pcm), 3200):
            await asyncio.sleep(
                max(0, t + (i + len(pcm[i : i + 3200])) / 32000 - time.monotonic())
            )
            yield pcm[i : i + 3200]
        end = t + len(pcm) / 32000

    async for result in engine.listen(frames()):
        if not result.final and result.text and first is None:
            first = round(1000 * (time.monotonic() - t), 2)
        if result.final:
            latency = round(1000 * (time.monotonic() - end), 2)
            final = result
    return {
        "hypothesis": final.text,
        "detected": final.language,
        "partial_ms": first,
        "final_ms": latency,
        "seconds": len(pcm) / 32000,
    }


def sample():
    seen = set()
    for d in fixtures():
        key = d["group"], d["language"]
        if key not in seen:
            yield d
            seen.add(key)


async def synthetic(engine, cache, out, workers):
    gate = asyncio.Semaphore(workers)
    done = (
        {json.loads(x)["id"] for x in out.read_text().splitlines()}
        if out.exists()
        else set()
    )

    async def one(d):
        if d["id"] in done:
            return
        async with gate:
            pcm = (cache / (d["id"] + ".pcm")).read_bytes()
            async with asyncio.timeout(180):
                record = await measure(engine, pcm)
            with out.open("a") as f:
                print(
                    json.dumps(dict(id=d["id"], **record), ensure_ascii=False), file=f
                )

    await asyncio.gather(
        *(one(d) for d in (sample() if isinstance(engine, Transcribe) else fixtures()))
    )


def audio(path):
    import subprocess

    return subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-ar",
            "16000",
            "-ac",
            "1",
            "-f",
            "s16le",
            "-",
        ]
    )


async def recordings(engine, out):
    assert not isinstance(engine, Transcribe)
    for path in sorted(Path("data/organiser/Recordings").glob("Rec*.m4a")):
        if out.exists() and any(
            json.loads(line)["id"] == path.stem for line in out.read_text().splitlines()
        ):
            continue
        result = await measure(engine, audio(path))
        with out.open("a") as f:
            print(json.dumps(dict(id=path.stem, **result), ensure_ascii=False), file=f)


async def owner():
    from scripts.speech_scores import aggregate

    refs = []
    rows = []
    engine = Whisper()
    for line in Path("bench/owner/SCRIPT.md").read_text().splitlines():
        if not line.startswith("| ") or not line[2].isdigit():
            continue
        key, lang, text = [part.strip() for part in line.strip("|").split("|")]
        path = Path("bench/owner/audio") / (key + ".wav")
        if not path.exists():
            continue
        refs.append({"id": key, "language": lang, "group": "owner", "text": text})
        rows.append({"id": key, **await measure(engine, audio(path))})
    if not rows:
        raise SystemExit("No owner recordings")
    print(json.dumps(aggregate(refs, rows, "local"), indent=2))


async def run():
    import argparse

    from scripts.speech_scores import score
    from voice.gpu import Tunnel

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=["score", "local", "gpu", "owner", "aws", "openai"]
    )
    parser.add_argument(
        "--cache", type=Path, default=Path("../logs/evidence-02b/tts-kajal-pcm")
    )
    parser.add_argument("--out", type=Path, default=Path("../logs/evidence-02b"))
    args = parser.parse_args()
    if args.mode == "score":
        score()
        return
    if args.mode == "owner":
        await owner()
        return
    if args.mode == "aws":
        # Older TC1 results are part of the sample too. Do not re-spend on completed IDs.
        prior = Path("bench/results/aws.jsonl")
        if prior.exists() and {r["id"] for r in sample()} <= {
            json.loads(line)["id"] for line in prior.read_text().splitlines()
        }:
            raise SystemExit("Sample complete. Use score to replay without charges.")
        engine = Transcribe(session(), live=False)
    elif args.mode == "openai":
        from voice.openai_speech import Realtime

        engine = Realtime()
    else:
        engine = Tunnel() if args.mode == "gpu" else Whisper()
    args.out.mkdir(parents=True, exist_ok=True)
    workers = 3 if args.mode in ("openai", "gpu") else 1
    async with asyncio.TaskGroup() as tasks:
        if args.mode != "aws":
            clips = recordings(engine, args.out / ("rec-" + args.mode + ".jsonl"))
            if args.mode == "openai":
                tasks.create_task(clips)
            else:
                await clips
        tasks.create_task(
            synthetic(engine, args.cache, args.out / (args.mode + ".jsonl"), workers)
        )


if __name__ == "__main__":
    asyncio.run(run())
