"""One Gnani WebSocket per utterance. Never retain PCM, credentials or text."""

import asyncio
import base64
import json
import logging
import os
from time import monotonic

from websockets.asyncio.client import connect

from app.languages import REGIONAL, code
from dialogue import accessibility
from voice import speech_usage
from voice.offline import speech_hint
from voice.openai_speech import detect, spoken_labels
from voice.providers import Transcript
from voice.recognition import confidence, unsupported
from voice.tempo import tempo
from voice.timing import mark

# Disable handshake and frame logging even with application debug logging.
WIRE_LOG = logging.getLogger("voice.gnani.socket")
WIRE_LOG.disabled = True

# Curated from data/kb/passages.jsonl. Only public names, never caller context.
KEYTERMS = [
    "AU Small Finance Bank",
    "Royale",
    "Altura",
    "Altura Plus",
    "NOMO",
    "SPONT",
    "FCNR",
    "NRE",
    "NRO",
    "NEFT",
    "RTGS",
    "IMPS",
    "Ivy",
    "Eternity",
    "Zenith",
    "Vetta",
    "AU 0101",
    "UPI",
    "ECOM",
    "POS",
    "ATM",
    "EMI",
    "FD",
    "RuPay",
    "fixed deposit",
    "savings account",
    "debit card",
    "credit card",
]
VOICES = {
    **{k: ("timbre-v3.0", "Shruthi", k + "-IN") for k in REGIONAL},
    "en": ("timbre-v3.0", "Shruthi", "en-IN"),
    "hi": ("timbre-v3.0", "Shruthi", "hi-IN"),
    "hinglish": ("timbre-v2.5", "Poorvi", "hi-en"),
}


def socket(path, **options):
    key = os.environ.get("GNANI_API_KEY", "").strip()
    if not key or os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        raise RuntimeError("Gnani unavailable")
    return connect(
        "wss://api.vachana.ai" + path,
        additional_headers={"x-api-key-id": key, **options},
        logger=WIRE_LOG,
        proxy=None,
        open_timeout=4,
        close_timeout=1,
    )


class GnaniRecogniser:
    def __init__(self, max_bytes=31 * 32000):
        self.limit = (max_bytes + 1023) // 1024 * 1024

    async def listen(self, chunks):
        connection = socket(
            "/stt/v3/stream",
            **{
                "x-model": "prisma-v3.0",
                "lang_code": "indic-auto",
                "x-format": "codemix",
                "x-topic": "Retail banking at AU Small Finance Bank",
                "x-keyterms": json.dumps(KEYTERMS),
                "x-sample-rate": "16000",
                "x-max-speech-s": "30",
            },
        )
        ticket = speech_usage.reserve("gnani", "asr", self.limit)
        async with connection as ws:
            if json.loads(await asyncio.wait_for(ws.recv(), 4))["type"] != "connected":
                raise RuntimeError("Gnani STT unavailable")
            mark("asr_ready")
            events = asyncio.Queue()

            async def send():
                leftover = b""
                size = 0
                due = monotonic()

                async def frame(data):
                    nonlocal due, size
                    size += len(data)
                    if size > self.limit:
                        raise ValueError("ASR length")
                    await asyncio.sleep(max(0, due - monotonic()))
                    await ws.send(data)
                    due = max(due + 0.032, monotonic())

                async for chunk in chunks:
                    data = leftover + chunk
                    whole = len(data) // 1024 * 1024
                    for i in range(0, whole, 1024):
                        await frame(data[i : i + 1024])
                    leftover = data[whole:]
                if leftover:
                    await frame(leftover.ljust(1024, b"\0"))
                await ws.send('{"type":"commit"}')
                mark("commit")
                # A commit on silence has no acknowledgement. Drain events
                # already in flight before checking outstanding segments.
                await asyncio.wait_for(await ws.ping(), 3)
                events.put_nowait({"type": "eof", "size": size})

            async def receive():
                while True:
                    events.put_nowait(json.loads(await ws.recv()))

            def wake(task):
                events.put_nowait({"type": "done", "task": task})

            tasks = [asyncio.create_task(send()), asyncio.create_task(receive())]
            for task in tasks:
                task.add_done_callback(wake)
            segments = {}
            scores = {}
            languages = {}
            started = 0
            size = None
            try:
                while True:
                    try:
                        msg = await asyncio.wait_for(
                            events.get(),
                            timeout=(
                                None
                                if size is None
                                else 5
                                if started > len(segments) or not segments
                                else 0.25
                            ),
                        )
                    except TimeoutError:
                        if not segments or started > len(segments):
                            raise
                        break
                    kind = msg["type"]
                    if kind == "done":
                        msg["task"].result()
                    elif kind == "error":
                        raise RuntimeError("Gnani STT error")
                    elif kind == "eof":
                        size = msg["size"]
                    elif kind == "speech_start":
                        started += 1
                    elif kind == "transcript" and msg.get("is_final", True):
                        index = msg["segment_index"]
                        segments[index] = (msg["text"] or "").strip()
                        scores[index] = confidence(msg)
                        languages[index] = msg.get("detected_language_code")
                        text = " ".join(segments[i] for i in sorted(segments)).strip()
                        if size and len(segments) >= started:
                            break
                        yield Transcript(text, detect(text), False)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
            if not segments or sorted(segments) != list(range(1, len(segments) + 1)):
                raise ValueError("Missing transcript")
            speech_usage.finish_asr(ticket, size)
            score = min((s for s in scores.values() if s is not None), default=None)
            regional = next(
                (
                    code(languages[i])
                    for i in sorted(languages)
                    if code(languages[i]) in REGIONAL
                ),
                None,
            )
            lang = next(
                (c for c in languages.values() if unsupported(c)),
                regional or detect(text),
            )
            yield Transcript(text, lang, True, confidence=score)


class GnaniSynthesiser:
    async def speak(self, text, language):
        model, voice, code = VOICES[language]
        text = spoken_labels(speech_hint(text, language))
        if not 0 < len(text) <= 2048:
            raise ValueError("Invalid TTS length")
        connection = socket("/api/v1/tts")
        ticket = speech_usage.reserve("gnani", "tts", len(text))
        speed = accessibility.speed(language)
        # The Hinglish provider returned a shorter clip at 0.85. Stretch
        # normal PCM once locally when possible, never stack the two.
        async with connection as ws:
            with tempo(
                speed.get("speed") if language == "hinglish" else None
            ) as convert:
                await ws.send(
                    json.dumps(
                        {
                            "model": model,
                            "voice": voice,
                            **({} if convert else speed),
                            "language": code,
                            "text": text,
                            "audio_config": {
                                "sample_rate": 16000,
                                "container": "raw",
                                "encoding": "linear_pcm",
                            },
                        }
                    )
                )
                odd = b""
                played = False
                while True:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), 5))
                    if msg["type"] == "audio":
                        data = odd + base64.b64decode(
                            msg["data"]["audio"], validate=True
                        )
                        size = len(data) // 2 * 2
                        odd = data[size:]
                        if size:
                            mark("tts_byte")
                            played = True
                            pcm = convert(data[:size]) if convert else data[:size]
                            if pcm:
                                yield pcm
                    elif msg["type"] == "complete" and played and not odd:
                        speech_usage.finish_tts(ticket)
                        if convert and (tail := convert()):
                            yield tail
                        return
                    elif msg["type"] not in ("start", "connected"):
                        raise RuntimeError("Gnani synthesis failed")
