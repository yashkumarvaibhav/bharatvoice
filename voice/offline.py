"""Isolate eSpeak NG's process-global callback. Only trusted assistant text on stdin."""

import asyncio
import re
import sys
from contextlib import suppress

from app.languages import REGIONAL, RUPEE
from dialogue import accessibility


def speech_hint(text, language):
    # Preserve the final long vowel in Roman Hindi. Only change TTS input.
    if language == "hinglish":
        return re.sub(r"(?i)\bmahine\b", "महीने", text)
    return text


async def stop_process(proc):
    if proc.returncode is None:
        with suppress(ProcessLookupError):
            proc.kill()
    # A child can already have exited with a paused stdout transport. Read
    # through EOF to resume the pipe and let asyncio close its descriptor.
    await proc.stdout.read()
    await proc.wait()


class Stock:
    async def speak(self, text, language):
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "voice.offline",
            language,
            *(["slow"] if accessibility.slow_voice.get() else []),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
        )
        try:
            pcm, _ = await proc.communicate(text.encode())
            if proc.returncode or not pcm:
                raise RuntimeError("Stock voice unavailable")
            for pos in range(0, len(pcm), 3200):
                yield pcm[pos : pos + 3200]
                await asyncio.sleep(0.06)
        finally:
            if proc.returncode is None or not proc.stdout.at_eof():
                await stop_process(proc)


def spoken_numbers(text, language):
    # Read labels digit by digit and keep monetary amounts whole.
    unit = {**RUPEE, "en": "rupees", "hi": "रुपये", "hinglish": "रुपये"}[language]
    import calendar

    from dialogue.personal_speech import HINDI_MONTHS

    def speak(m):
        if m[2]:
            return m[2]
        if not m[1]:
            # Only masked endings have four digits. Counts and rates stay whole.
            return " ".join(m[0]) if len(m[0]) == 4 else m[0]
        value = m[1].replace(",", "")
        if language == "en" and "," in m[1]:
            whole, dot, fraction = value.partition(".")
            remaining = int(whole)
            words = []
            for magnitude, name in (
                (10000000, "crore"),
                (100000, "lakh"),
                (1000, "thousand"),
            ):
                n, remaining = divmod(remaining, magnitude)
                if n:
                    words.append(f"{n} {name}")
            if remaining or dot or not words:
                words.append(f"{remaining}{dot}{fraction}")
            value = " ".join(words)
        return f"{value} {unit}"

    months = "|".join([*calendar.month_name[1:], *HINDI_MONTHS[1:]])
    if language in REGIONAL:
        from dialogue.indic.phrases import MONTHS
        from dialogue.indic_numbers import WORDS

        # Amounts, years and masked labels have different pronunciations.
        digits = WORDS[language].split()[:10]

        def label(m):
            return " ".join(digits[int(d)] for d in m[0])

        names = "|".join(MONTHS[language].split())
        text = re.sub(
            rf"(\d{{1,2}} (?:{names}) \d{{4}})|(?<![₹\d,])\d{{4}}(?![\d,]\d)",
            lambda m: m[1] or label(m),
            text,
        )
        return re.sub(
            r"₹(\d+(?:,\d+)*(?:\.\d+)?)",
            lambda m: m[1].replace(",", "") + " " + unit,
            text,
        )
    return re.sub(
        rf"₹(\d+(?:,\d+)*(?:\.\d+)?)|(\d{{1,2}} (?:{months}) \d{{4}})|\d+", speak, text
    )


if __name__ == "__main__":
    import audioop
    import base64

    from voice.speak import render

    language = sys.argv[1]
    text = spoken_numbers(speech_hint(sys.stdin.read(), language), language)
    audio = render(
        language if language in REGIONAL else ("en" if language == "en" else "hi"),
        text,
        slow=sys.argv[2:] == ["slow"],
    )
    sys.stdout.buffer.write(
        audioop.ratecv(
            base64.b64decode(audio["pcm"]), 2, 1, audio["rate"], 16000, None
        )[0]
    )
