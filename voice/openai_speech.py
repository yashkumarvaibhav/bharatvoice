"""Private demo project only. Reuse a clean Realtime connection only within one call."""

import asyncio
import audioop
import base64
import json
import os
import re
import sqlite3
from contextlib import AsyncExitStack, closing
from pathlib import Path

from app.languages import REGIONAL, script_language
from dialogue import accessibility
from dialogue.budget import Limit, provider_attempt
from voice import speech_usage
from voice.offline import speech_hint
from voice.providers import Transcript, language
from voice.recognition import confidence
from voice.timing import mark

LEDGER = Path.home() / ".local/state/bharatvoice/02b-openai.sqlite3"
KEY = Path.home() / ".config/aureka/openai-api-key-demo.env"
MODEL = "gpt-live-transcribe"
ASR_COST = 8_783_334


def headers():
    if os.getenv("CI"):
        raise RuntimeError("Speech API disabled in CI")
    if os.getenv("BV_HOSTED") == "1":
        key = os.environ.get("OPENAI_API_KEY_DEMO", "").strip()
        if not key:
            raise RuntimeError("Demo credential missing")
        return {"Authorization": "Bearer " + key}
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
    if regional := script_language(text):
        return regional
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
    def __init__(self, *, capped=False, max_bytes=None):
        self.max_bytes = max_bytes
        self.capped = capped
        self.idle = None
        self.early_commit = capped
        self.standby = None

    def for_call(self):
        return Realtime(capped=self.capped, max_bytes=self.max_bytes)

    async def warm_standby(self):
        # One additional call-local socket. No audio is sent until a
        # separately reserved decode needs it. Never share across callers.
        if self.capped and self.standby is None:
            self.standby = self.for_call()
            await self.standby.warm()

    @property
    def ready(self):
        return self.idle is not None or (
            self.standby is not None and self.standby.idle is not None
        )

    async def close(self):
        if self.standby:
            await self.standby.close()
            self.standby = None
        if self.idle:
            stack, _ = self.idle
            self.idle = None
            await stack.aclose()

    async def warm(self):
        # Capacity one, scoped to the call. Never send audio until reserved.
        async with AsyncExitStack() as stack:
            try:
                ws = await self.open(stack)
            except Exception:  # noqa: BLE001 - normal open retries before any audio
                return
            if self.idle is None:
                self.idle = stack.pop_all(), ws

    async def open(self, stack):
        from websockets.asyncio.client import connect

        ws = await stack.enter_async_context(
            connect(
                "wss://api.openai.com/v1/realtime?intent=transcription",
                additional_headers=headers(),
                proxy=None,
                close_timeout=2,
            )
        )
        options = {
            "format": {"type": "audio/pcm", "rate": 24000},
            "transcription": {"model": MODEL},
            "turn_detection": None,
        }
        if self.capped:
            options["transcription"].update(
                delay="low",
                keywords=[
                    "debit card",
                    "credit card",
                    "ATM",
                    "ECOM",
                    "fixed deposit",
                    "EMI",
                ],
            )
        await ws.send(
            json.dumps(
                {
                    "type": "session.update",
                    "session": {"type": "transcription", "audio": {"input": options}},
                }
            )
        )
        async with asyncio.timeout(15):
            while True:
                event = json.loads(await ws.recv())
                check(event)
                if event["type"] == "session.updated":
                    return ws

    async def listen(self, chunks):
        if self.idle is None and self.standby and self.standby.idle:
            mark("asr_standby")
            async for hypothesis in self.standby.listen(chunks):
                yield hypothesis
            return
        length = 0
        if self.max_bytes is not None:
            reservation = speech_usage.reserve("openai", "asr", self.max_bytes)
        elif self.capped:
            from dialogue.budget import reserve as charge

            ticket = charge("openai", "asr", ASR_COST, limit=20)
        # Overlapping generations never share an in-flight stream.
        async with AsyncExitStack() as stack:
            if self.capped and self.max_bytes is None:
                stack.enter_context(provider_attempt(ticket))
            if self.idle:
                owner, ws = self.idle
                self.idle = None
                stack.push_async_callback(owner.aclose)
                if ws.close_code is not None:
                    ws = await self.open(stack)
                else:
                    mark("asr_reuse")
            else:
                ws = await self.open(stack)
            mark("asr_ready")

            async def send():
                nonlocal length
                state = None
                samples = 0
                async for frame in chunks:
                    data, state = audioop.ratecv(frame, 2, 1, 16000, 24000, state)
                    samples += len(data) // 2
                    if self.max_bytes is not None:
                        length += len(frame)
                        if length > self.max_bytes:
                            raise Limit("ASR length")
                    elif self.capped:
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
                        text = event["transcript"] or ""
                        break
                else:
                    raise RuntimeError("Incomplete transcript")
            if self.max_bytes is not None:
                speech_usage.finish_asr(reservation, length)
            if self.capped and self.idle is None:
                self.idle = (stack.pop_all(), ws)
        yield Transcript(text, detect(text), True, confidence=confidence(event))


def spoken_labels(text):
    # Spell only scoped last-four identifiers. Preserve whole rupee amounts,
    # dates, rates and tenures for the stock voice.
    return re.sub(
        r"(?i)(\bending(?: in)? |खाते |\baccount |अंतिम अंक,? |\bcard |कार्ड |\bending, |\bends in )([0-9]{4}(?:, [0-9]{4})*)(?!\d)",
        lambda m: m[1] + ", ".join(" ".join(label) for label in m[2].split(", ")),
        text,
    )


class MiniSpeech:
    def acknowledgement(self, language, text):
        return b"".join(self.prompts.get((language, text), ()))

    def __init__(self, *, capped=False, caller=False):
        self.capped = capped
        self.caller = caller
        self.local_reads = os.getenv("LOCAL_MONEY_VOICE") == "1"
        self.prompts = {}
        self.public_audio = {}
        self.warming = {}
        self.client = None

    async def close(self):
        if self.client:
            await self.client.aclose()
            self.client = None

    def verified_audio(self, text, language):
        if accessibility.slow_voice.get():
            return None
        from dialogue.answers import approved

        if (language, text) in self.public_audio and approved():
            return self.public_audio[language, text]
        return None

    async def warm_public(self, language):
        from dialogue.answers import approved
        from dialogue.public_cache import entries, render

        if self.caller or not self.capped or not approved():
            return
        async with self.warming.setdefault(language, asyncio.Lock()):

            async def prepare(anchor):
                text = render(anchor, language).text
                if (language, text) in self.public_audio:
                    return
                try:
                    pcm = tuple([c async for c in self.speak(text, language)])
                except Exception:  # noqa: BLE001 - optional prefetch fails closed
                    return
                if pcm and approved():
                    self.public_audio[language, text] = pcm

            anchors = list(entries())
            for start in range(0, len(anchors), 3):
                await asyncio.gather(*(prepare(k) for k in anchors[start : start + 3]))

    async def warm(self, language):
        if language in REGIONAL:
            return
        # Fixed public templates only, held in RAM. Never speculate about a
        # target, action, result or caller. Playback requires exact text.
        from dialogue.actions import switch_question
        from dialogue.answers import answer, block_question, dispute_offer
        from dialogue.refusals import LINES
        from voice.waiting import library

        # Reusable public introductions only. Revalidate the whole reply and
        # its sources during retrieval as usual before matching any audio.
        openings = []
        for topic in (
            "compare savings and FD",
            "zero balance savings",
            "FD overdraft",
            "FD premature penalty",
        ):
            reply = answer(topic, language)
            if reply.citations:
                openings.append(re.split(r"(?<=[.!?।])\s+", reply.text, maxsplit=1)[0])
        fixed = {
            "en": (
                "Verify on the secure keypad.",
                "Debit or credit card?",
                "Temporary or permanent block?",
                "Which banking service do you need?",
                "I can't verify that.",
            ),
            "hi": (
                "सुरक्षित कीपैड पर सत्यापन करें।",
                "डेबिट या क्रेडिट कार्ड?",
                "अस्थायी या स्थायी रोक?",
                "किस बैंकिंग सेवा की ज़रूरत है?",
                "मैं इसकी पुष्टि नहीं कर सकती।",
            ),
            "hinglish": (
                "Secure keypad par verify kijiye.",
                "Debit card ya credit card?",
                "Temporary ya permanent block?",
                "Kaunsi banking service chahiye?",
                "Main iski pushti nahi kar sakti.",
            ),
        }[language]
        i = ("en", "hi", "hinglish").index(language)
        denials = [
            re.split(r"(?<=[.!?।])\s+", pair[i][0], maxsplit=1)[0]
            for reason, pair in LINES.items()
            if reason != "override"
        ]
        switches = [
            switch_question(language, f"{verb}_{channel}")
            for verb in ("disable", "enable")
            for channel in ("ecom", "atm", "pos")
        ]

        # Start the dispute question during the greeting, independently of
        # the verification prompt. Only the final trusted text can select it.
        async def prepare(text):
            if (language, text) not in self.prompts:
                try:
                    chunks = [part async for part in self.speak(text, language)]
                except Limit:
                    raise
                except Exception:  # noqa: BLE001 - optional prefetch
                    return False
                if chunks:
                    self.prompts[language, text] = chunks
            return True

        priority = [
            *library(language),
            dispute_offer(language).text,
            fixed[0],
            *openings[:1],
            re.split(r"(?<=[.!?।])\s+", LINES["override"][i][0], maxsplit=1)[0],
            denials[0],
            fixed[-1],
            fixed[-2],
            block_question(language, False),
        ]
        async with asyncio.TaskGroup() as group:
            for text in priority:
                group.create_task(prepare(text))
        await self.warm_public(language)
        for text in (
            *fixed[1:3],
            *switches,
            block_question(language, True),
            *denials[1:],
            *openings[1:],
        ):
            if not await prepare(text):
                return

    async def speak(self, text, language):

        if not accessibility.slow_voice.get() and (
            cached := self.prompts.get((language, text))
        ):
            mark("cached")
            for part in cached:
                yield part
            return

        auth = headers()
        text = speech_hint(text, language)
        prompt = "Read the supplied reply exactly, clearly in Indian English, Hindi or Hinglish as written. Read numeric strings digit by digit."
        if self.capped:
            from dialogue.budget import reserve as charge

            # Reserve the full synthesis before opening the provider stream.
            text = spoken_labels(text)
            ticket = charge("openai", "tts", len(text) * 15000)
        else:
            reserve(characters=len(text) + len(prompt))
        with provider_attempt(ticket if self.capped else None):
            async for pcm in self._synthesize(
                auth, prompt, text, **accessibility.speed(language)
            ):
                yield pcm

    async def _synthesize(self, auth, prompt, text, **options):
        import httpx

        body = {
            **options,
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
            odd = b""
            async for chunk in response.aiter_bytes():
                mark("tts_byte")
                data = odd + chunk
                size = len(data) // 2 * 2
                odd = data[size:]
                pcm, state = audioop.ratecv(data[:size], 2, 1, 24000, 16000, state)
                if pcm:
                    yield pcm
            if odd:
                raise RuntimeError("Truncated PCM")


class DemoMiniSpeech(MiniSpeech):
    """02d mini TTS with independent, non-refundable per-request reservations."""

    async def speak(self, text, language):
        auth = headers()
        text = spoken_labels(speech_hint(text, language))
        prompt = (
            "Read exactly as written, clearly in Indian English, Hindi or Hinglish."
        )
        ticket = speech_usage.reserve("openai", "tts", len(text))
        async for pcm in self._synthesize(
            auth, prompt, text, **accessibility.speed(language)
        ):
            yield pcm
        speech_usage.finish_tts(ticket)
