"""Free rehearsal. Ignore PCM contents and submit a fixed SIMULATED scenario."""

from voice.providers import Transcript


class Rehearsal:
    async def listen(self, chunks):
        async for _ in chunks:
            yield Transcript("", "en", False)
        yield Transcript("Permanently block my debit card", "en", True)

    async def speak(self, text, language):
        yield b"\x00\x10" * 1600

    def acknowledgement(self, language, text):
        # The free rehearsal uses a fixed tone and never needs stock filler speech.
        return None
