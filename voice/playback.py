"""Ordered, cancellable synthesis of a trusted first sentence and its remainder."""

import asyncio
import re
from contextlib import aclosing, suppress

from voice.timing import current, mark


async def sentences(tts, text, language, *, public=False, opening=None):
    from dialogue.table_speech import spoken

    text = spoken(text, language)
    if (
        public
        and hasattr(tts, "verified_audio")
        and (pcm := tts.verified_audio(text, language))
    ):
        if opening:
            await opening.close()
        mark("public_audio")
        for chunk in pcm:
            yield chunk
        return
    parts = re.split(r"(?<=[.!?।])\s+", text, maxsplit=1)
    first = opening or tts
    if len(parts) == 1:
        async with aclosing(first.speak(text, language)) as audio:
            async for chunk in audio:
                yield chunk
        return

    rest = asyncio.Queue(8)

    async def prefetch():
        # Don't attribute the tail's first byte to the opening sentence.
        current.set(None)
        async with aclosing(tts.speak(parts[1], language)) as audio:
            async for chunk in audio:
                await rest.put(chunk)
        await rest.put(None)

    task = asyncio.create_task(prefetch())
    started = False
    try:
        async with aclosing(first.speak(parts[0], language)) as audio:
            async for chunk in audio:
                started = True
                yield chunk
        if not started:
            raise RuntimeError("Missing first sentence")
        while True:
            if task.done():
                await task
            # A failed producer also wakes a blocked consumer.
            item = asyncio.create_task(rest.get())
            try:
                await asyncio.wait([item, task], return_when=asyncio.FIRST_COMPLETED)
                if task.done():
                    await task
                chunk = await item
            finally:
                item.cancel()
            if chunk is None:
                return
            yield chunk
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
