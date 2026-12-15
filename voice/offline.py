"""Isolate eSpeak NG's process-global callback. Only trusted assistant text on stdin."""

import asyncio
import re
import sys


class Stock:
    async def speak(self, text, language):
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "voice.offline",
            language,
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
            if proc.returncode is None:
                proc.kill()
                await proc.wait()


def spoken_numbers(text, language):
    # Read labels digit by digit and keep monetary amounts whole.
    unit = {"en": "rupees", "hi": "रुपये", "hinglish": "रुपये"}[language]
    return re.sub(
        r"₹(\d[\d,]*(?:\.\d+)?)|\d+",
        lambda m: f"{m[1].replace(',', '')} {unit}" if m[1] else " ".join(m[0]),
        text,
    )


if __name__ == "__main__":
    import audioop
    import base64

    from voice.speak import render

    language = sys.argv[1]
    text = spoken_numbers(sys.stdin.read(), language)
    audio = render("en" if language == "en" else "hi", text)
    sys.stdout.buffer.write(
        audioop.ratecv(
            base64.b64decode(audio["pcm"]), 2, 1, audio["rate"], 16000, None
        )[0]
    )
