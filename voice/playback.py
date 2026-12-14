"""Ordered, cancellable synthesis of a trusted first sentence and its remainder."""

import asyncio
import re
from contextlib import suppress

from voice.timing import current


async def sentences(tts, text, language):
    parts = re.split(r"(?<=[.!?।])\s+", text, maxsplit=1)
    if len(parts) == 1:
        async for chunk in tts.speak(text, language):
            yield chunk
        return

    rest = asyncio.Queue(8)

    async def prefetch():
        # Don't attribute the tail's first byte to the opening sentence.
        current.set(None)
        async for chunk in tts.speak(parts[1], language):
            await rest.put(chunk)
        await rest.put(None)

    task = None
    try:
        async for chunk in tts.speak(parts[0], language):
            if task is None:
                task = asyncio.create_task(prefetch())
            yield chunk
        if task is None:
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
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
