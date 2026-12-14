"""Private demo project only. One dedicated Realtime connection per utterance."""

import asyncio
import audioop
import base64
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from voice.providers import Transcript, language
from voice.timing import mark

LEDGER = Path.home() / ".local/state/bharatvoice/02b-openai.sqlite3"
KEY = Path.home() / ".config/aureka/openai-api-key-demo.env"
MODEL = "gpt-live-transcribe"


def headers():
    if os.getenv("CI"):
        raise RuntimeError("Speech API disabled in CI")
    for line in KEY.read_text().splitlines():
        name, _, value = line.removeprefix("export ").partition("=")
        if name.strip() == "OPENAI_API_KEY_DEMO" and value.strip():
            return {"Authorization": "Bearer " + value.strip().strip("\"'")}
    raise RuntimeError("Demo credential missing")


# Charged samples and TTS inputs from this step, even on a new checkout.
BASELINE = (33_264_214, 352)


def reserve(samples=0, characters=0, *, path=LEDGER):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS speech(id INTEGER PRIMARY KEY, samples INTEGER, chars INTEGER)"
        )
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT samples,chars FROM speech WHERE id=1").fetchone() or (
            0,
            0,
        )
        n, c = max(row[0], BASELINE[0]) + samples, max(row[1], BASELINE[1]) + characters
        if min(samples, characters) < 0 or n > 40 * 60 * 24000 or c > 5000:
            raise RuntimeError("OpenAI step cap exhausted")
        db.execute("INSERT OR REPLACE INTO speech VALUES (1,?,?)", (n, c))
        return {"samples_24k": n, "minutes": n / 1440000, "characters": c}


def detect(text):
    # The API has no reliable utterance-level language field.
    if re.search(
        r"\b(mera|mere|meri|mujhe|kya|hain?|karna|karo|nahi|batao|bataiye|chahiye)\b",
        text.casefold(),
    ):
        return "hinglish"
    return language(text, {"hi" if re.search("[अ-ह]", text) else "en"})


def check(event):
    if event["type"] == "error" or event["type"].endswith(".failed"):
        code = event.get("error", {}).get("code") or "provider_error"
        raise RuntimeError(
            code if re.fullmatch("[a-z_]{1,64}", code) else "provider_error"
        )


class Realtime:
    def __init__(self, *, capped=False):
        self.capped = capped

    async def listen(self, chunks):
        from websockets.asyncio.client import connect

        if self.capped:
            from dialogue.budget import reserve as charge

            # At most 302 x 100 ms including pre-roll. Bill 31 seconds up front.
            charge("openai", "asr", 8_783_334)
        async with connect(
            "wss://api.openai.com/v1/realtime?intent=transcription",
            additional_headers=headers(),
            proxy=None,
            close_timeout=2,
        ) as ws:
            options = {
                "format": {"type": "audio/pcm", "rate": 24000},
                "transcription": {"model": MODEL},
                "turn_detection": None,
            }
            await ws.send(
                json.dumps(
                    {
                        "type": "session.update",
                        "session": {
                            "type": "transcription",
                            "audio": {"input": options},
                        },
                    }
                )
            )
            async with asyncio.timeout(15):
                while True:
                    event = json.loads(await ws.recv())
                    check(event)
                    if event["type"] == "session.updated":
                        mark("asr_ready")
                        break

            async def send():
                state = None
                samples = 0
                async for frame in chunks:
                    data, state = audioop.ratecv(frame, 2, 1, 16000, 24000, state)
                    samples += len(data) // 2
                    if self.capped:
                        if samples > 31 * 24000:
                            raise RuntimeError("ASR limit")
                    else:
                        reserve(samples=len(data) // 2)
                    await ws.send(
                        json.dumps(
                            {
                                "type": "input_audio_buffer.append",
                                "audio": base64.b64encode(data).decode(),
                            }
                        )
                    )
                await ws.send(json.dumps({"type": "input_audio_buffer.commit"}))
                mark("commit")

            text = ""
            item = None
            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(send())
                async for raw in ws:
                    event = json.loads(raw)
                    check(event)
                    kind = event["type"]
                    if kind == "input_audio_buffer.committed":
                        item = event["item_id"]
                    elif kind == "conversation.item.input_audio_transcription.delta":
                        text += event["delta"]
                        yield Transcript(text, detect(text), False)
                    elif (
                        kind == "conversation.item.input_audio_transcription.completed"
                    ):
                        if not item or event["item_id"] != item:
                            raise ValueError("Unexpected transcription item")
                        text = event["transcript"]
                        break
                else:
                    raise RuntimeError("Incomplete transcript")
            yield Transcript(text, detect(text), True)


class MiniSpeech:
    def __init__(self, *, capped=False, caller=False):
        self.capped = capped
        self.caller = caller
        self.client = None

    async def close(self):
        if self.client:
            await self.client.aclose()
            self.client = None

    async def speak(self, text, language):
        import httpx

        auth = headers()
        prompt = "Read the supplied reply exactly, clearly in Indian English, Hindi or Hinglish as written. Read numeric strings digit by digit."
        if self.capped:
            from dialogue.budget import reserve as charge

            # Character-priced streaming is bounded even on cancelled synthesis.
            text = re.sub(r"(?<!\d)\d{4}(?!\d)", lambda m: " ".join(m[0]), text)
            charge("openai", "tts", len(text) * 15000)
        else:
            reserve(characters=len(text) + len(prompt))
        body = {
            "model": "gpt-4o-mini-tts",
            "voice": "coral",
            "instructions": prompt,
            "input": text,
            "response_format": "pcm",
        }
        if self.capped:
            body.update(model="tts-1", voice="alloy" if self.caller else "nova")
            del body["instructions"]
        if self.client is None:
            self.client = httpx.AsyncClient(
                trust_env=False, timeout=30, limits=httpx.Limits(keepalive_expiry=60)
            )
        async with self.client.stream(
            "POST",
            "https://api.openai.com/v1/audio/speech",
            headers=auth,
            json=body,
        ) as response:
            if response.status_code != 200:
                raise RuntimeError(f"Speech status {response.status_code}")
            state = None
            async for chunk in response.aiter_bytes(4800):
                mark("tts_byte")
                pcm, state = audioop.ratecv(chunk, 2, 1, 24000, 16000, state)
                yield pcm
