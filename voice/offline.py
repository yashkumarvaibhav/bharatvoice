"""Isolate eSpeak NG's process-global callback. Only trusted assistant text on stdin."""

import asyncio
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


if __name__ == "__main__":
    import audioop
    import base64
    import re

    from voice.speak import render

    language = sys.argv[1]
    text = re.sub(r"\d+", lambda m: " ".join(m[0]), sys.stdin.read())
    audio = render("en" if language == "en" else "hi", text)
    sys.stdout.buffer.write(
        audioop.ratecv(
            base64.b64decode(audio["pcm"]), 2, 1, audio["rate"], 16000, None
        )[0]
    )
