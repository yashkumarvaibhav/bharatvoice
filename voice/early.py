"""Start one verified opening while the public writer finishes. Never publish here."""

import asyncio
import re
from contextlib import suppress
from contextvars import ContextVar

from voice.timing import mark

current_opening = ContextVar("current_opening", default=None)


class ClaimPublisher:
    """Apply the same speech boundary to speculative and final replies."""

    def __init__(self):
        self.callback = ContextVar("current_claim", default=None)

    def set(self, callback):
        return self.callback.set(callback)

    def reset(self, token):
        self.callback.reset(token)

    def get(self):
        from dialogue.table_speech import spoken

        callback = self.callback.get()
        if callback is None:
            return None

        def publish(text, language, source):
            callback(spoken(text, language), language, source)

        return publish


current_claim = ClaimPublisher()


class Opening:
    def __init__(self, tts):
        self.tts = tts
        self.loop = asyncio.get_running_loop()
        self.task = None
        self.closed = False

    def submit(self, line, language):
        # Called from the dialogue worker only after a complete claim passed.
        self.loop.call_soon_threadsafe(self.start, line, language)

    def start(self, line, language):
        if self.closed or self.task:
            return
        from dialogue.table_speech import spoken

        line = spoken(line, language)
        self.text = re.split(r"(?<=[.!?।])\s+", line, maxsplit=1)[0]
        self.language = language
        if self.tts.verified_audio(line, language):
            return
        self.audio = self.tts.speak(self.text, language)
        mark("opening_start")
        self.task = asyncio.create_task(anext(self.audio))

    async def close(self):
        self.closed = True
        if self.task:
            self.task.cancel()
            with suppress(asyncio.CancelledError, Exception):
                await self.task
            await self.audio.aclose()
            self.task = None

    async def speak(self, text, language):
        if (
            not self.closed
            and self.task
            and (text, language) == (self.text, self.language)
        ):
            try:
                first = await self.task
                mark("opening_used")
                yield first
                async for chunk in self.audio:
                    yield chunk
            finally:
                await self.close()
        else:
            await self.close()
            async for chunk in self.tts.speak(text, language):
                yield chunk
