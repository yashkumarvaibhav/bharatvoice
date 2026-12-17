"""One utterance per stream, mono signed little-endian PCM16 at 16 kHz."""

import asyncio
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str
    final: bool
    number_confidence: float | None = None
    confidence: float | None = None


class Recogniser(Protocol):
    def listen(self, chunks: AsyncIterator[bytes]) -> AsyncIterator[Transcript]: ...


class Synthesiser(Protocol):
    def speak(self, text: str, language: str) -> AsyncIterator[bytes]: ...


def language(text, codes):
    if {"en", "hi"} <= codes or (
        re.search("[a-z]", text, re.IGNORECASE) and re.search("[अ-ह]", text)
    ):
        return "hinglish"
    return next(iter(sorted(codes)), "unknown")


class Whisper:
    def __init__(self):
        from faster_whisper import WhisperModel

        self.model = WhisperModel(
            "small",
            device="cpu",
            compute_type="int8",
            cpu_threads=4,
            local_files_only=True,
        )

    def decode(self, pcm, final):
        import numpy as np

        samples = np.frombuffer(pcm, dtype="<i2").astype("float32") / 32768
        parts, info = self.model.transcribe(
            samples,
            beam_size=1,
            temperature=0.0,
            max_new_tokens=400 if final else 25,
            condition_on_previous_text=False,
        )
        text = " ".join(p.text.strip() for p in parts)
        return Transcript(text, language(text, {info.language}), final)

    async def listen(self, chunks):
        pcm = bytearray()
        partial = None
        threshold = 32000
        async for chunk in chunks:
            pcm.extend(chunk)
            if partial and partial.done():
                yield partial.result()
                partial = None
            if not partial and len(pcm) >= threshold:
                partial = asyncio.create_task(
                    asyncio.to_thread(self.decode, bytes(pcm[-128000:]), False)
                )
                threshold = len(pcm) + 32000 * 15
        if partial:
            yield await partial
        yield await asyncio.to_thread(self.decode, bytes(pcm), True)
