"""Paired 02d SIMULATED speech. Default is a free rebuild from numeric receipts."""

import argparse
import asyncio
import audioop
import hashlib
import json
import os
import wave
from contextlib import aclosing
from pathlib import Path
from time import monotonic

from scripts.bench_speech import audio
from scripts.speech_scores import distance, lines, normalise, stats
from voice.gnani import GnaniRecogniser, GnaniSynthesiser
from voice.offline import Stock
from voice.openai_speech import DemoMiniSpeech, Realtime
from voice.speech_usage import usage

OUT = Path("bench/results-02d")
SAMPLES = Path("bench/local-02d")
PROVIDERS = ("gnani", "openai")
PROMPTS = {
    "en": [
        "How can I help you today?",
        "Which savings account do you mean?",
        "Would you like to hear that again?",
    ],
    "hi": [
        "मैं आपकी क्या सहायता कर सकती हूँ?",
        "आप किस बचत खाते की बात कर रहे हैं?",
        "क्या मैं फिर से बताऊँ?",
    ],
    "hinglish": [
        "Main aapki kaise help kar sakti hoon?",
        "Aap kaunsa savings account chahte hain?",
        "Kya main balance phir se bataun?",
    ],
}


def inputs():
    for row in lines(Path("bench/unverified.jsonl")):
        yield row, Path("data/organiser/Recordings") / (row["id"] + ".m4a")
    script = Path("bench/owner/SCRIPT.md")
    owner = {p.stem: p for p in (script.parent / "audio").glob("*.wav")}
    hindi = []
    for line in script.read_text().splitlines():
        if line.startswith("| ") and line[2].isdigit():
            key, lang, text = [part.strip() for part in line.strip("|").split("|")]
            if key in owner:
                yield (
                    {"id": key, "language": lang, "text": text, "status": "owner"},
                    owner[key],
                )
            if lang == "hi":
                hindi.append(
                    {
                        "id": "stock-" + key,
                        "language": lang,
                        "text": text,
                        "status": "synthetic-espeak",
                    }
                )
    if not any(row["id"][-2:] in owner for row in hindi):
        for row in hindi:
            yield row, None


def errors(reference, text):
    a, b = normalise(reference), normalise(text)
    c, d = "".join(a), "".join(b)
    return {
        "words": len(a),
        "word_errors": distance(a, b),
        "chars": len(c),
        "char_errors": distance(c, d),
    }


async def recognise(engine, pcm, ref):
    # Same scheduled microphone timeline even if one provider is slow to connect.
    start = monotonic()
    end = (
        max(
            min(pos + 3200, len(pcm))
            for pos in range(0, len(pcm), 3200)
            if audioop.rms(pcm[pos : pos + 3200], 2) > 400
        )
        / 32000
    )

    async def frames():
        for pos in range(0, len(pcm), 3200):
            frame = pcm[pos : pos + 3200]
            await asyncio.sleep(
                max(0, start + (pos + len(frame)) / 32000 - monotonic())
            )
            yield frame

    async with (
        asyncio.timeout(len(pcm) / 32000 + 30),
        aclosing(engine.listen(frames())) as stream,
    ):
        async for result in stream:
            if result.final:
                return dict(
                    final_ms=round(1000 * (monotonic() - start - end), 2),
                    last_voice_s=end,
                    seconds=len(pcm) / 32000,
                    **errors(ref["text"], result.text),
                )
    raise RuntimeError("Missing final")


async def sample(engine, text, language, path):
    first = None
    start = monotonic()
    pcm = bytearray()
    async with asyncio.timeout(25):
        async for part in engine.speak(text, language):
            if part and first is None:
                first = monotonic()
            pcm.extend(part)
    stop = monotonic()
    if not pcm or len(pcm) % 2:
        raise ValueError("Invalid speech")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        f.writeframes(pcm)
    return {
        "first_ms": round(1000 * (first - start), 2),
        "total_ms": round(1000 * (stop - start), 2),
        "seconds": len(pcm) / 32000,
        "characters": len(text),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def hindi_check(out, samples):
    # Separate sensitivity analysis. Both recognisers see both synthetic
    # voices. Verify the locally rendered samples before uploading audio.
    for r in lines(out / "tts.jsonl"):
        if r["language"] != "hi":
            continue
        key = r["provider"] + "-" + r["id"]
        path = samples / (key + ".wav")
        if hashlib.sha256(path.read_bytes()).hexdigest() != r["sha256"]:
            raise ValueError("Unexpected sample")
        yield (
            {
                "id": key,
                "text": PROMPTS["hi"][int(r["id"][-1]) - 1],
                "language": "hi",
                "status": "synthetic-" + r["provider"],
            },
            path,
        )


async def run(stage, pilot, out):
    samples = SAMPLES if out == OUT else out / "samples"
    out.mkdir(parents=True, exist_ok=True)
    receipt = out / (stage + ".jsonl")
    done = (
        {(r["id"], r["provider"]): r for r in lines(receipt)}
        if receipt.exists()
        else {}
    )

    def save(meta, result):
        with receipt.open("a") as f:
            print(json.dumps(meta | result), file=f)
        print(meta["id"], meta["provider"], "complete", flush=True)

    async def pair(index, ref, path):
        if path:
            pcm = audio(path)
        else:
            pcm = b"".join(
                [p async for p in Stock().speak(ref["text"], ref["language"])]
            )
        digest = hashlib.sha256(pcm).hexdigest()

        async def one(name):
            if previous := done.get((ref["id"], name)):
                if previous["sha256"] != digest:
                    raise ValueError("Audio changed")
                return
            engine = (
                GnaniRecogniser(len(pcm))
                if name == "gnani"
                else Realtime(capped=True, max_bytes=len(pcm))
            )
            meta = {
                "id": ref["id"],
                "language": ref["language"],
                "status": ref["status"],
                "sha256": digest,
                "provider": name,
            }
            try:
                save(meta, await recognise(engine, pcm, ref))
            finally:
                if name == "openai":
                    await engine.close()

        await asyncio.sleep(index * 2)
        async with asyncio.TaskGroup() as group:
            for name in PROVIDERS:
                group.create_task(one(name))

    if stage != "tts":
        clips = list(inputs() if stage == "asr" else hindi_check(out, samples))
        if pilot:
            clips = clips[:1]
        for i in range(0, len(clips), 3):
            async with asyncio.TaskGroup() as group:
                for j, (ref, path) in enumerate(clips[i : i + 3]):
                    group.create_task(pair(j, ref, path))
        return
    mini = DemoMiniSpeech()
    try:
        for i in range(3):
            for lang, prompts in PROMPTS.items():
                key = f"{lang}-{i + 1}"
                for name in PROVIDERS:
                    if (key, name) in done:
                        continue
                    engine = GnaniSynthesiser() if name == "gnani" else mini
                    await asyncio.sleep(1.1)
                    result = await sample(
                        engine, prompts[i], lang, samples / f"{name}-{key}.wav"
                    )
                    save({"id": key, "language": lang, "provider": name}, result)
                if pilot:
                    return
    finally:
        await mini.close()


def choose(gnani, openai):
    reasons = []
    # Compare unrounded corpus word errors with a common denominator.
    if 100 * (gnani["word_errors"] - openai["word_errors"]) > 2 * openai["words"]:
        reasons.append("WER")
    if gnani["first_ms"]["p50"] - openai["first_ms"]["p50"] > 300:
        reasons.append("first_audio")
    if gnani["speech_inr"] > openai["speech_inr"]:
        reasons.append("cost")
    return {"selected": "openai" if reasons else "gnani", "reasons": reasons}


def aggregate(asr, tts):
    # Recorded Hindi supersedes the development-only stock proxy.
    if any(r["language"] == "hi" and r["status"] == "owner" for r in asr):
        asr = [r for r in asr if r["status"] != "synthetic-espeak"]
    # Planning case: 20s submitted, 30s spoken (300 chars), 10s other.
    prices = {
        "gnani": 20 * 20 / 3600 + 300 * 18 / 10000,
        "openai": 92.33 * (20 * 0.017 + 30 * 0.015) / 60,
    }
    report = {}
    for lang in PROMPTS:
        pair = {}
        for provider in PROVIDERS:

            def select(rows, lang=lang, provider=provider):
                return [
                    r
                    for r in rows
                    if (r["language"], r["provider"]) == (lang, provider)
                ]

            inputs = select(asr)
            outputs = select(tts)
            if not inputs or len(outputs) != 3:
                raise ValueError("Incomplete language")
            row = {
                key: sum(r[key] for r in inputs)
                for key in ("words", "chars", "word_errors", "char_errors")
            }
            row.update(
                files=len(inputs),
                wer_pct=round(100 * row["word_errors"] / row["words"], 4),
                cer_pct=round(100 * row["char_errors"] / row["chars"], 4),
                final_ms=stats([r["final_ms"] for r in inputs]),
                first_ms=stats([r["first_ms"] for r in outputs]),
                total_ms=stats([r["total_ms"] for r in outputs]),
                speech_inr=round(prices[provider], 6),
                combined_inr=round(prices[provider] + 1.68, 6),
            )
            pair[provider] = row
        for rows, fields in [
            (asr, ("id", "sha256", "status", "words", "chars")),
            (tts, ("id", "characters")),
        ]:

            def keys(provider, rows=rows, fields=fields, lang=lang):
                return sorted(
                    tuple(r[k] for k in fields)
                    for r in rows
                    if r["language"] == lang and r["provider"] == provider
                )

            if keys("gnani") != keys("openai") or len(set(keys("gnani"))) != len(
                keys("gnani")
            ):
                raise ValueError("Unpaired results")
        report[lang] = pair | choose(**pair)
    return report


def summary(out):
    result = aggregate(lines(out / "asr.jsonl"), lines(out / "tts.jsonl"))
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paid", choices=["asr", "tts", "hindi-check"])
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument(
        "--out",
        type=Path,
        default=OUT,
        help="Receipt directory. Use a fresh path under bench/local-02d for new samples.",
    )
    args = parser.parse_args()
    if args.paid:
        if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
            raise SystemExit("Paid speech disabled in CI")
        if args.out != OUT and not args.out.resolve().is_relative_to(SAMPLES.resolve()):
            raise SystemExit("Use bench/local-02d for new runs")
        try:
            asyncio.run(run(args.paid, args.pilot, args.out))
        except Exception as exc:  # noqa: BLE001 - do not print provider details
            while isinstance(exc, ExceptionGroup):
                exc = exc.exceptions[0]
            raise SystemExit("Stopped: " + type(exc).__name__) from None
        finally:
            (args.out / "usage.json").write_text(json.dumps(usage(), indent=2) + "\n")
    else:
        summary(args.out)


if __name__ == "__main__":
    main()
