"""Language selection and single-attempt fallback at the speech boundary."""

import asyncio
import hashlib
import json
import os
from contextlib import aclosing, suppress
from tempfile import NamedTemporaryFile

from app.languages import LANGUAGES
from dialogue.budget import Limit
from voice import speech_usage
from voice.gnani import VOICES, GnaniRecogniser, GnaniSynthesiser
from voice.offline import Stock
from voice.openai_speech import DemoMiniSpeech, Realtime
from voice.timing import mark
from voice.waiting import library

DEFAULTS = dict.fromkeys(LANGUAGES, "gnani")
MAX_BYTES = 31 * 32000


def providers():
    routes = {
        lang: os.getenv("SPEECH_" + lang.upper(), default)
        for lang, default in DEFAULTS.items()
    }
    if not set(routes.values()) <= {"openai", "gnani"}:
        raise ValueError("Invalid speech route")
    return RoutedRecogniser(routes), RoutedSynthesiser(routes)


class RoutedRecogniser:
    early_commit = True
    cancel_prefix = True

    def __init__(self, routes):
        self.routes = routes
        self.language = "en"
        self.gnani = GnaniRecogniser()
        self.openai = Realtime(capped=True, max_bytes=MAX_BYTES)
        self.timeout = 6

    def for_call(self):
        return RoutedRecogniser(self.routes)

    async def close(self):
        await self.openai.close()

    async def listen(self, chunks):
        # One independent owner of the mic iterator. Cancelling a failing
        # provider must never cancel the unread part of the caller's turn.
        history = []
        frames = asyncio.Queue()
        deadline = None

        async def collect():
            size = 0
            try:
                async for chunk in chunks:
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise Limit("ASR length")
                    history.append(chunk)
                    frames.put_nowait(chunk)
            finally:
                frames.put_nowait(None)
                if deadline and not deadline.expired():
                    deadline.reschedule(
                        asyncio.get_running_loop().time() + self.timeout
                    )

        async def feed():
            while (frame := await frames.get()) is not None:
                yield frame
            await capture

        async def replay():
            await capture
            for frame in history:
                yield frame

        capture = asyncio.create_task(collect())
        try:
            if self.routes[self.language] == "gnani":
                try:
                    async with (
                        asyncio.timeout(40) as deadline,
                        aclosing(self.gnani.listen(feed())) as stream,
                    ):
                        async for result in stream:
                            if result.final:
                                if not capture.done():
                                    raise ValueError("Incomplete final")
                                await capture
                                break
                            yield result
                        else:
                            raise ValueError("Missing final")
                except Limit:
                    raise
                except Exception:  # noqa: BLE001 - provider boundary
                    mark("asr_fallback")
                else:
                    yield result
                    return
                finally:
                    deadline = None
                await capture
                source = replay()
            else:
                source = feed()
            async with aclosing(self.openai.listen(source)) as stream:
                async for result in stream:
                    yield result
        finally:
            capture.cancel()
            await asyncio.gather(capture, return_exceptions=True)


class RoutedSynthesiser:
    # Preserve the live path's local-only protection for private reads.
    local_reads = True

    def __init__(self, routes):
        self.routes = routes
        self.gnani = GnaniSynthesiser()
        self.openai = DemoMiniSpeech()
        self.timeout = 5
        self.clips = {}

    def acknowledgement(self, language, text):
        # Only reviewed clips are admitted by warm_fillers. Never synthesise
        # caller-supplied text on a cache miss.
        return self.clips.get((language, text))

    async def warm_fillers(self, *, cache_only=False):
        directory = speech_usage.PATH.parent / "waiting"
        slots = asyncio.Semaphore(3)

        async def prepare(language, text):
            key = json.dumps([VOICES[language], language, text, "mono-s16le-16000"])
            path = directory / (hashlib.sha256(key.encode()).hexdigest() + ".pcm")
            with suppress(OSError):
                pcm = path.read_bytes()
                if pcm and len(pcm) % 2 == 0:
                    self.clips[language, text] = pcm
                    return

            if cache_only:
                return
            async with slots:
                try:
                    # Bypass reply fallback, including retries through OpenAI.
                    async with asyncio.timeout(12):
                        pcm = b"".join(
                            [chunk async for chunk in self.gnani.speak(text, language)]
                        )
                except Exception:  # noqa: BLE001 - provider boundary, skip cue
                    return
            if not pcm or len(pcm) % 2:
                return
            self.clips[language, text] = pcm
            with suppress(OSError):
                directory.mkdir(parents=True, exist_ok=True)
                with NamedTemporaryFile(dir=directory, delete=False) as tmp:
                    tmp.write(pcm)
                os.replace(tmp.name, path)

        await asyncio.gather(
            *(
                prepare(lang, text)
                for lang, route in self.routes.items()
                if route == "gnani"
                for text in library(lang)
            )
        )

    async def close(self):
        await self.openai.close()

    async def speak(self, text, language):
        if self.routes[language] == "gnani":
            played = False
            try:
                async with aclosing(self.gnani.speak(text, language)) as stream:
                    while True:
                        async with asyncio.timeout(self.timeout):
                            part = await anext(stream, None)
                        if part is None:
                            if played:
                                return
                            raise ValueError("Empty synthesis")
                        if part:
                            played = True
                            yield part
            except Limit:
                raise
            except Exception:
                # Once any audio left this generator, the safe resume offset
                # is unknown. Fail closed instead of replaying a banking claim.
                if played:
                    raise
                mark("tts_fallback")
        played = False
        async with aclosing(self.openai.speak(text, language)) as stream:
            async for part in stream:
                if part:
                    played = True
                    yield part
        if not played:
            # The fallback stream completed without audio. Read the same
            # checked text locally, never replay after partial playback.
            async for part in Stock().speak(text, language):
                yield part
