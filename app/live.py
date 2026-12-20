"""Live SIMULATED phone. One trusted adapter and one audio stream per socket."""

import asyncio
import audioop
import json
import logging
import os
import re
import secrets
import unicodedata
from collections import deque
from contextlib import ExitStack, aclosing, asynccontextmanager, nullcontext, suppress
from pathlib import Path
from time import monotonic

import psycopg
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.demo import AccessDenied, Demo
from app.languages import AGAIN, GREET, LANGUAGES, UNSUPPORTED
from control.local import LocalCall
from control.policy import Control, identify, lookup_key
from dialogue import accessibility
from dialogue.budget import Limit
from dialogue.cache_writer import LIMIT as WRITER_LIMIT
from dialogue.llm import Model
from dialogue.session import redact
from voice.cloud import StreamFailure, Transcribe
from voice.early import Opening, current_claim, current_opening
from voice.fake import Rehearsal
from voice.offline import Stock
from voice.playback import sentences
from voice.private import Standby, private_audio
from voice.providers import Recogniser, Synthesiser, Transcript, Whisper
from voice.recognition import PERSON, RETRY, retry_reason
from voice.timing import current, mark, relative
from voice.waiting import context, library, select

# Partial captions are provisional. Only display closed banking vocabulary, never numbers.
CAPTION_VOCABULARY = (
    "account accounts agent balance bank block both card charges check credit "
    "debit deposit dispute emi english fd fixed gaya hai have help hindi "
    "hinglish how i in interest is kar karo kitna loan lost me mera mere much "
    "my paisa payment permanent please rate savings separately show switch "
    "tell temporarily the to transaction what with your अंग्रेजी कर कार्ड "
    "कितना क्रेडिट खाते डेबिट पैसा बचत बताओ बैलेंस ब्लॉक में मेरे हिंदी है"
)
WORDS = frozenset(CAPTION_VOCABULARY.split())
WELCOME = {
    **GREET,
    "en": "Hello. I'm A U's automated assistant. How can I help?",
    "hi": "नमस्ते। मैं ए यू की स्वचालित सहायक हूँ। मैं आपकी क्या मदद कर सकती हूँ?",
    "hinglish": "नमस्ते। मैं AU की automated assistant हूँ। मैं आपकी क्या help कर सकती हूँ?",
}
PAUSED = {"verify", "confirm"}
REPEAT = {
    **AGAIN,
    "en": "Could you repeat your last question?",
    "hi": "क्या आप अपना आखिरी सवाल दोहरा सकते हैं?",
    "hinglish": "Apna last sawaal repeat karenge?",
}


def caption(text):
    safe = redact(text)
    # Partial clauses are lossy. Suppress the entire caption for actions and negatives.
    if re.search(
        r"block|lost|खो|ब्लॉक|permanent|temporar|\b(?:not|never|no|don.t|mat|nahi|nahin|band|chalu|off|on|stop|cancel|disable|enable|wait|except|only|sirf)\b|नही|मत|बंद|रुक|चालू|रद्द",
        safe,
    ):
        return ""
    return " ".join(w for w in re.sub(r"[.,?!।]", " ", safe).split() if w in WORDS)[
        -90:
    ]


def spoken_turn(text):
    # Restore only an explicitly scoped last-four slot, before Session's own secret check.
    text = "".join(
        str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text.casefold()
    )
    numbers = {
        w: str(i)
        for words in (
            "zero one two three four five six seven eight nine",
            "शून्य एक दो तीन चार पाँच छह सात आठ नौ",
        )
        for i, w in enumerate(words.split())
    }
    unit = r"(?:[0-9]|" + "|".join(numbers) + ")"

    def suffix(match):
        parts = re.split(r"[ ,-]+", match[2])
        return match[1] + "".join(numbers.get(w, w) for w in parts)

    text = re.sub(
        r"(\bending (?:in )?|आखिरी )("
        + unit
        + "(?:[ ,-]+"
        + unit
        + r"){3})(?![ ,-]*"
        + unit
        + r")(?!\w)",
        suffix,
        text,
    )
    # Hindi commonly puts the ending before the product.
    text = re.sub(
        r"()(?<![0-9])("
        + unit
        + "(?:[ ,-]+"
        + unit
        + r"){3})(?= वाले (?:डेबिट कार्ड|खाते))",
        suffix,
        text,
    )
    return redact(text)


def speech_mode():
    name = os.getenv("SPEECH", "local")
    # Older hosted launchers use "openai" to request live speech.
    if os.getenv("BV_HOSTED") == "1" and name == "openai":
        return "gnani"
    return name


def providers():
    name = speech_mode()
    if name == "fake":
        return Rehearsal(), Rehearsal()
    if name == "gnani":
        from voice.routing import providers as routed

        return routed()
    if name == "openai":
        from voice.openai_speech import MiniSpeech, Realtime

        return Realtime(capped=True), MiniSpeech(capped=True)
    if name == "local":
        return Whisper(), Stock()
    if name == "gpu-dev":
        from voice.gpu import Tunnel

        return Tunnel(), Stock()
    if name == "aws":
        from voice.cloud import session

        return Transcribe(session()), Stock()
    raise ValueError("Unknown speech provider")


@asynccontextmanager
async def lifespan(app):
    app.state.engines = providers()
    app.state.ack = {}
    tts = app.state.engines[1]
    warm = None
    if hasattr(tts, "warm_fillers"):
        # One service-wide warmup. A slow provider must not block readiness.
        warm = asyncio.create_task(tts.warm_fillers())
    elif not hasattr(tts, "acknowledgement"):

        async def prepare(lang, words):
            app.state.ack[lang, words] = b"".join(
                [c async for c in Stock().speak(words, lang)]
            )

        for language in LANGUAGES:
            await asyncio.gather(*(prepare(language, t) for t in library(language)))
    app.state.key = secrets.token_bytes(32)
    try:
        yield
    finally:
        if warm:
            warm.cancel()
            with suppress(asyncio.CancelledError):
                await warm
        if hasattr(tts, "close"):
            await tts.close()


demo = Demo() if os.getenv("BV_HOSTED") == "1" else None
app = FastAPI(lifespan=lifespan, openapi_url=None, redirect_slashes=False)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=demo.hosts if demo else ["localhost", "127.0.0.1"],
)


@app.get("/")
def home():
    return FileResponse("web/landing.html") if demo else phone()


@app.get("/healthz")
def health():
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3) as conn:
        if conn.execute("SELECT count(*) FROM bank_transaction").fetchone() != (1742,):
            return HTMLResponse("SIMULATED seed unavailable", 503)
    return {"status": "ok", "bank": "SIMULATED"}


@app.get("/softphone")
def phone():
    connect = (
        " ".join(o.replace("https:", "wss:") for o in sorted(demo.origins))
        if demo
        else "ws://127.0.0.1:* ws://localhost:*"
    )
    html = (
        Path("web/softphone.html")
        .read_text()
        .replace(
            '<header class="bar">',
            Path("web/caller.html").read_text() + '<header class="bar">',
        )
        .replace("connect-src 'none'", "connect-src 'self' " + connect)
    )
    if demo:
        mode = speech_mode()
        html = html.replace("<body>", f'<body data-demo="{mode}">')
    return HTMLResponse(
        html.replace('href="phone.css"', 'href="/web/phone.css"')
        .replace(
            'src="local.js"',
            'src="/web/local.js"></script><script defer src="/web/live.js"',
        )
        .replace('src="phone.js"', 'src="/web/phone.js"'),
        headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"},
    )


@app.get("/voice/{name}")
def script(name: str):
    if name in {"browser.js", "session.js"}:
        return FileResponse("voice/" + name)
    return HTMLResponse("", 404)


class Stream:
    def __init__(self, ws, call, asr: Recogniser, tts: Synthesiser):
        self.ws, self.call, self.asr, self.tts = ws, call, asr, tts
        self.output = self.input = None
        self.pre = deque(maxlen=3)
        self.frames = None
        self.busy = False
        self.serial = asyncio.Lock()
        self.generation = 0
        self.paused = call.phase in PAUSED
        self.last_voice = None
        self.ack = None
        self.early = None
        self.cancel_notice = None
        self.last_phrase = None
        self.reply_started = False
        self.wait_context = "product"
        self.play_until = 0
        self.public_playback = False
        self.timings = []
        self.profiles = []
        self.history = []
        self.guard = None
        self.standby = None
        self.warm = None
        self.connecting = None
        self.remaining = demo.turns if demo else None
        self.greeted = False
        self.recognition_failures = 0

    def turn(self):
        if self.remaining is not None:
            if not self.remaining:
                raise Limit
            self.remaining -= 1

    def end_wait(self):
        if self.ack:
            self.ack.cancel()
            self.ack = None

    def begin_reply(self):
        self.reply_started = True
        self.end_wait()

    async def stop(self, *, listening=False):
        if self.public_playback and (
            monotonic() < self.play_until or self.output and not self.output.done()
        ):
            self.call.session.cut_public()
        self.public_playback = False
        self.end_wait()
        # The TaskGroup still owns cancelled producers. A provider's socket
        # close can take seconds. Never block the stop event or mic on it.
        output, self.output = self.output, None
        opening, self.early = self.early, None
        if output:
            output.cancel()
        if opening:
            self.tasks.create_task(self.close_opening(opening, output))
        await self.ws.send_json({"type": "stop", "listening": listening})

    async def produce(self, play, *args, **kwargs):
        token = accessibility.slow_voice.set(getattr(self.call, "slow", False))
        try:
            await play(*args, **kwargs)
        except Limit:
            raise
        except Exception:
            # A cancelled provider can raise during socket cleanup. Only
            # propagate errors belonging to the current playback task.
            if self.output is asyncio.current_task():
                raise

        finally:
            accessibility.slow_voice.reset(token)

    async def close_opening(self, opening, output):
        # The output may itself be consuming the opening generator.
        if output:
            with suppress(asyncio.CancelledError):
                await output
        await opening.close()

    async def acknowledge(self, generation, ready=None):
        if getattr(self.call, "slow", False):
            return  # Waiting clips are pre-recorded at normal speed.
        # Preserve the spacing of both cues if recognition itself ran late.
        end = self.last_voice if ready is None else max(self.last_voice, ready - 1.3)
        for delay in (1.3, 3.1):
            await asyncio.sleep(max(0, end + delay - monotonic()))
            if (
                generation != self.generation
                or self.reply_started
                or not self.busy
                or self.paused
                or self.call.phase in PAUSED
                or getattr(self.call.session, "pending", None)
            ):
                return
            language = (
                getattr(getattr(self.call, "regional", None), "language", None)
                or self.call.session.language
            )
            kind = "long" if delay > 3 else self.wait_context
            phrase = select(language, kind, self.last_phrase)
            pcm = (
                self.tts.acknowledgement(language, phrase)
                if hasattr(self.tts, "acknowledgement")
                else getattr(app.state, "ack", {}).get((language, phrase))
            )
            if pcm:
                self.last_phrase = phrase
                await self.ws.send_json({"type": "ack"})
                # A backpressured header may have yielded to a reply or a cut.
                if generation != self.generation or self.reply_started:
                    return
                await self.ws.send_bytes(pcm)

    async def speak(
        self, text, language, ended=None, *, private_read=False, deferred=None
    ):
        mark("tts_start")
        if private_read:
            mark("local_reads")
            # No opening, public cache, sentence prefetch or provider fallback.
            audio = (
                self.tts.speak("", language)
                if isinstance(self.tts, Rehearsal)
                else private_audio(text, language, self.standby)
            )
        else:
            if self.standby:
                if self.call.phase == "verify":
                    await self.standby.prepare(language)
                else:
                    await self.standby.close()
            if isinstance(self.tts, Stock):
                mark("stock")
            audio = sentences(
                self.tts,
                text,
                language,
                public=deferred is not None,
                opening=self.early if deferred else None,
            )
        async with aclosing(audio) as pcm:
            async for chunk in pcm:
                if self.output is not asyncio.current_task():
                    return
                if not self.reply_started:
                    self.begin_reply()
                mark("pcm")
                if deferred is not None:
                    # Cut any waiting audio as soon as the checked first buffer
                    # arrives. Never queue the answer behind a filler.
                    self.busy = False
                    await self.ws.send_json({"type": "stop"})
                    await self.ws.send_json({"type": "reply", "view": deferred})
                    self.public_playback = True
                    deferred = None
                self.play_until = max(monotonic(), self.play_until) + len(chunk) / 32000
                if ended is not None:
                    self.timings.append(
                        round(1000 * (asyncio.get_running_loop().time() - ended))
                    )
                    ended = None
                await self.ws.send_bytes(chunk)
                mark("sent")
                if (timer := current.get()) and "reported" not in timer:
                    self.profiles.append(relative(timer))
                    mark("reported")
        if self.output is asyncio.current_task():
            await self.ws.send_json({"type": "done"})

    async def send_view(self, view):
        # The keypad gets a separate, transient frame. Never add digits to the
        # dialogue view, including the final view after streamed public claims.
        sms = None
        if view.get("kind") == "verify" and isinstance(self.call, LocalCall):
            sms = await asyncio.to_thread(self.call.issue_otp, view["cursor"])
            if self.call.cursor != view["cursor"]:
                return False
        await self.ws.send_json({"type": "reply", "view": view})
        if sms and self.call.cursor == view["cursor"]:
            await self.ws.send_json(sms)
        return True

    async def reply(self, view, ended=None):
        generation = self.generation
        self.paused = self.call.phase in PAUSED
        deferred = (
            view
            if ended
            and not view.get("protected_speech")
            and view.get("kind") == "answer"
            and view.get("sources")
            and self.ack
            else None
        )
        self.busy = bool(deferred)
        if not deferred:
            await self.stop()
            if generation != self.generation:
                return
            if not await self.send_view(view) or generation != self.generation:
                return
        self.pre.clear()
        self.play_until = 0
        self.public_playback = False
        self.output = self.tasks.create_task(
            self.produce(
                self.speak,
                view["text"],
                view["language"],
                ended,
                deferred=deferred,
                private_read=view.get("protected_speech", view.get("kind") == "read"),
            )
        )

    def claim_stream(self, generation):
        """Bridge checked worker claims to cancellable, ordered socket playback."""
        loop = asyncio.get_running_loop()
        queue = asyncio.Queue()
        queued = False
        finished = False

        def enqueue(text, language):
            nonlocal queued
            # A delayed worker callback must never replace the final output
            # with a new queue that will never receive its closing view.
            if finished or generation != self.generation or not text.strip():
                return
            if not queued:
                self.output = self.tasks.create_task(
                    self.produce(self.play_claims, queue, generation)
                )
                queued = True
            queue.put_nowait((text, language))

        def publish(text, language, source):
            loop.call_soon_threadsafe(enqueue, text, language)

        current_claim.set(publish)

        def finish(view):
            nonlocal finished
            finished = True
            if not queued:
                return False
            self.paused = self.call.phase in PAUSED
            self.pre.clear()
            queue.put_nowait((view, None))
            return True

        return finish

    async def play_claims(self, queue, generation):
        spoken = []
        while generation == self.generation:
            item, language = await queue.get()
            if generation != self.generation:
                return
            if isinstance(item, dict):
                # The trusted adapter owns the final cursor, audit, team and keypad.
                view = item
                tail = view["text"]
                # Only subtract claims that actually produced audio.
                for line in spoken:
                    tail = tail.replace(line, "", 1).strip()
                self.busy = False
                self.end_wait()
                if not spoken:
                    await self.ws.send_json({"type": "stop"})
                if not await self.send_view(view):
                    return
                if tail:
                    await self.speak(
                        tail,
                        view["language"],
                        private_read=view.get(
                            "protected_speech", view["kind"] == "read"
                        ),
                    )
                else:
                    await self.ws.send_json({"type": "done"})
                return
            audible = False
            async with aclosing(
                sentences(self.tts, item, language, public=True)
            ) as pcm:
                async for chunk in pcm:
                    if (
                        generation != self.generation
                        or self.output is not asyncio.current_task()
                    ):
                        return
                    if not chunk:
                        continue
                    if not spoken and not audible:
                        self.begin_reply()
                        self.public_playback = True
                        self.play_until = 0
                        await self.ws.send_json({"type": "stop"})
                        await self.ws.send_json({"type": "reply", "view": None})
                        mark("pcm")
                        if self.last_voice:
                            self.timings.append(
                                round(1000 * (monotonic() - self.last_voice))
                            )
                    self.play_until = (
                        max(monotonic(), self.play_until) + len(chunk) / 32000
                    )
                    await self.ws.send_bytes(chunk)
                    audible = True
                    mark("sent")
                    if (timer := current.get()) and "reported" not in timer:
                        self.profiles.append(relative(timer))
                        mark("reported")

            if audible:
                spoken.append(item)

    async def recognition_retry(self, reason, generation):
        # This is a voice prompt only. Do not advance the trusted adapter's
        # cursor, change pending choices, or accept a transfer on its behalf.
        self.end_wait()
        language = (
            getattr(getattr(self.call, "regional", None), "language", None)
            or self.call.session.language
        )
        await asyncio.to_thread(
            self.call.control._audit,
            self.call.ids["call_id"],
            "recognition_retry",
            reason,
        )
        if generation != self.generation:
            return
        self.recognition_failures += 1
        prompts = RETRY if self.recognition_failures == 1 else PERSON
        await self.reply(
            {
                "bank": "SIMULATED",
                "cursor": self.call.cursor,
                "kind": "clarify",
                "language": language,
                "text": UNSUPPORTED if reason == "language" else prompts[language],
                "sources": [],
            },
            self.last_voice,
        )

    async def recognise(self, frames, generation, timer, previous=None):
        current.set(timer)
        mark("asr_start")
        # During a brief pause the preceding decode is usually just about
        # to return a clean socket. Queue PCM while waiting a bounded time
        # instead of immediately paying for another cold handshake.
        if previous and not previous.done() and not getattr(self.asr, "ready", False):
            mark("asr_wait")
            await asyncio.wait([previous], timeout=0.7)
            if generation != self.generation:
                return

        async def read():
            while (frame := await frames.get()) is not None:
                yield frame

        if hasattr(self.asr, "routes"):
            self.asr.language = (
                getattr(getattr(self.call, "regional", None), "language", None)
                or self.call.session.language
            )
        async with aclosing(self.asr.listen(read())) as stream:
            await self.consume_hypotheses(stream, generation)

    async def consume_hypotheses(self, stream, generation):
        async def hypotheses():
            async for result in stream:
                yield result
                if result.final:
                    return
            # A clean end with only provisional captions is not a usable final.
            yield Transcript("", "unknown", True)

        async for hypothesis in hypotheses():
            if generation != self.generation:
                continue
            if hypothesis.final:
                mark("final")
                if self.guard:
                    # Overlap finalisation with the long-pause guard. Never
                    # submit a clipped request, even when ASR finishes early.
                    await self.guard.wait()
                    if generation != self.generation:
                        return
                    mark("guard_clear")
                if not self.busy:
                    raise ValueError("premature final")
                async with self.serial:
                    if generation != self.generation:
                        return
                    if reason := retry_reason(
                        hypothesis,
                        self.speech_frames,
                        accepting=isinstance(self.call, LocalCall)
                        and self.call.accepts_offer(hypothesis.text),
                    ):
                        await self.recognition_retry(reason, generation)
                        return
                    self.recognition_failures = 0
                    if hypothesis.language in LANGUAGES:
                        self.call.session.detected = hypothesis.language
                    self.wait_context = context(spoken_turn(hypothesis.text))
                    # Never announce a lookup before we have a usable request.
                    self.ack = self.tasks.create_task(
                        self.acknowledge(generation, monotonic())
                    )
                    if (
                        not getattr(self.call, "slow", False)
                        and hasattr(self.tts, "verified_audio")
                        and getattr(self.tts, "capped", False)
                    ):
                        self.early = Opening(self.tts)
                        current_opening.set(self.early)
                    finish_claims = (
                        None if self.cancel_notice else self.claim_stream(generation)
                    )
                    mark("worker")
                    choice = getattr(self.call, "offered_choice", None)
                    safe = (
                        (choice and choice(hypothesis.text))
                        or spoken_turn(hypothesis.text)
                        or ("[redacted]" if hypothesis.text.strip() else "")
                    )
                    if hasattr(self.call, "speech"):
                        view = await asyncio.to_thread(
                            self.call.speech,
                            self.call.cursor,
                            safe,
                            getattr(hypothesis, "number_confidence", None),
                        )
                    else:
                        view = await asyncio.to_thread(
                            self.call.step, self.call.cursor, "turn", safe
                        )
                    if generation != self.generation:
                        # A worker thread cannot be cancelled safely. Invalidate any
                        # unpublished readback before processing the new utterance.
                        if self.call.phase in {"confirm", "verify"}:
                            cancelled = await asyncio.to_thread(
                                self.call.step, self.call.cursor, "cancel"
                            )
                            self.cancel_notice = cancelled["text"]
                        return
                    if (
                        not (view.get("text") or "").strip()
                        and self.call.phase not in PAUSED
                    ):
                        # An empty final must neither revive the superseded reply
                        # nor assert an outcome. Preserve the adapter's cursor.
                        view = view | {"text": REPEAT[view["language"]]}
                    if self.cancel_notice:
                        view["text"] = self.cancel_notice + " " + view["text"]
                        self.cancel_notice = None
                    mark("view")
                    if finish_claims and finish_claims(view):
                        return
                    self.busy = False
                    await self.reply(view, self.last_voice)
                return
            else:
                self.unfinished = bool(
                    re.search(
                        r"(?:\b(?:and|but|except|not|or|aur|lekin)|और|लेकिन|,)\s*$",
                        hypothesis.text.casefold(),
                    )
                )
                await self.ws.send_json(
                    {
                        "type": "partial",
                        "text": caption(hypothesis.text),
                        "language": hypothesis.language,
                    }
                )

    def expire_guard(self, guard):
        if self.guard is guard:
            self.clear_guard()

    def clear_guard(self):
        if self.guard:
            self.guard.set()
            self.guard = None
        self.history.clear()

    async def frame(self, pcm):
        if len(pcm) != 3200 or self.paused:
            return
        loud = audioop.rms(pcm, 2) > 400
        if self.frames is None:
            if self.guard and not loud:
                self.history.append(pcm)
                self.quiet += 1
                if self.quiet >= self.guard_frames:
                    self.clear_guard()
                return
            self.pre.append(pcm)
            if not loud:
                return
            self.turn()
            previous = None
            if getattr(self.asr, "early_commit", False):
                previous = self.input if self.guard else self.connecting
            if self.guard and getattr(self.asr, "cancel_prefix", False):
                # The guard prevents dispatch to Control. Replay all captured
                # PCM once and retire the speculative decode before it can
                # fail the call or start a fallback for the obsolete prefix.
                self.input.cancel()
                previous = None
            self.resumed = bool(self.guard)
            self.hesitated = False
            prefix = self.history + list(self.pre)
            self.clear_guard()
            self.generation += 1
            self.busy = False
            self.reply_started = False
            await self.stop(listening=True)
            self.frames = asyncio.Queue(310)
            self.wait_context = "product"
            self.timer = {}
            self.input = self.tasks.create_task(
                self.recognise(self.frames, self.generation, self.timer, previous)
            )
            self.count, self.quiet = len(prefix) - 1, 0
            self.unfinished = False
            self.voiced = 0
            if not self.resumed:
                self.speech_frames = 0
            self.history = prefix
            for item in prefix:
                self.frames.put_nowait(item)
            self.pre.clear()
        else:
            self.history.append(pcm)
            self.frames.put_nowait(pcm)
        if loud:
            self.hesitated |= self.quiet > 0
            self.voiced += 1
            self.speech_frames += 1
            self.last_voice = self.timer["speech_end"] = monotonic()
        self.count += 1
        self.quiet = 0 if loud else self.quiet + 1
        # gpt-live-transcribe requires manual commit. Keep longer waits
        # for short fragments, trailing conjunctions and segmented ASR.
        silence = (
            9
            if self.unfinished or self.voiced < 4 or isinstance(self.asr, Transcribe)
            else (3 if self.voiced >= 10 else 5)
        )
        self.guard_frames = 9
        if getattr(self.asr, "early_commit", False):
            # Commit starts decoding only. Keep the audio and wait for a
            # longer conversational pause before letting a final reach Control.
            self.guard_frames = 14 if self.unfinished else 12
            if not self.unfinished and self.voiced >= 3:
                # Short gaps in long clauses are common. A speculative
                # commit costs a full prefix decode on continuation, so
                # debounce pauses and back off after the first replay.
                if self.resumed:
                    silence = 6
                elif self.hesitated or self.voiced >= 15:
                    silence = 4
                else:
                    silence = 2 if self.voiced >= 7 else 3
        if self.quiet >= silence or self.count >= 300:
            if self.quiet < self.guard_frames and self.count < 300 - self.guard_frames:
                self.guard = asyncio.Event()
                guard = self.guard
                asyncio.get_running_loop().call_later(
                    (self.guard_frames - self.quiet) * 0.1, self.expire_guard, guard
                )
            else:
                self.clear_guard()
            self.timer["endpoint"] = monotonic()
            self.busy = True
            self.frames.put_nowait(None)
            self.frames = None

    async def event(self, data):
        action = data["action"]
        if action == "stop":
            if self.paused and self.call.phase in {"verify", "confirm"}:
                # Capture stays off. Explicit interruption voids the keypad
                # request through the same trusted cancellation path.
                await self.stop()
                view = await asyncio.to_thread(
                    self.call.step, self.call.cursor, "cancel"
                )
                await self.reply(view)
            else:
                if self.output and not self.output.done():
                    if self.busy:
                        self.generation += 1
                    self.busy = False
                await self.stop()
        elif action == "mute":
            self.end_wait()
            self.clear_guard()
            self.pre.clear()
            self.generation += 1
            self.busy = False
            if self.frames:
                self.input.cancel()
                self.frames = None
        elif not self.busy and not self.frames:
            if action == "greet" and self.call.phase == "ready":
                if self.greeted:
                    self.turn()
                self.greeted = True
                self.recognition_failures = 0
                lang = data["value"]
                if lang not in (*LANGUAGES, "mix"):
                    raise ValueError
                chosen = "hinglish" if lang == "mix" else lang
                self.call.session.language = chosen
                if hasattr(self.asr, "warm") and self.connecting is None:
                    self.connecting = self.tasks.create_task(self.asr.warm())
                    if hasattr(self.asr, "warm_standby"):
                        self.tasks.create_task(self.asr.warm_standby())
                if hasattr(self.tts, "warm") and self.warm is None:
                    self.warm = self.tasks.create_task(self.tts.warm(chosen))
                await self.stop()
                await self.ws.send_json({"type": "start"})
                self.output = self.tasks.create_task(
                    self.produce(
                        self.speak,
                        WELCOME[chosen],
                        chosen,
                    )
                )
            elif action in {"verify", "cancel", "confirm", "accept", "retry"}:
                self.turn()
                value = data.get("value") if action == "verify" else None
                view = await asyncio.to_thread(
                    self.call.step, data["cursor"], action, value
                )
                self.recognition_failures = 0
                await self.reply(view)

    async def run(self):
        try:
            async with asyncio.TaskGroup() as self.tasks:
                if not isinstance(self.tts, Rehearsal):
                    self.standby = Standby(self.tasks)
                await self.receive_events()
        finally:
            if self.standby:
                await self.standby.close()

    async def receive_events(self):
        while True:
            msg = await self.ws.receive()
            if msg["type"] == "websocket.disconnect":
                raise WebSocketDisconnect
            if msg.get("bytes") is not None:
                await self.frame(msg["bytes"])
            else:
                data = json.loads(msg.pop("text"))
                if not isinstance(data, dict) or "action" not in data:
                    raise ValueError("Invalid SIMULATED call event")
                await self.event(data)
                del data


def product_writer(dsn):
    """Shared text path for calls and product evaluation."""
    provider = Model("openai", "live")
    provider.knowledge_mode = "compact"
    provider.kb_dsn = dsn
    provider.writer_deadline = WRITER_LIMIT
    return provider


def open_call(key, caller_key=None):
    with ExitStack() as cleanup:
        conn = psycopg.connect(
            os.environ["DATABASE_URL"], autocommit=True, connect_timeout=3
        )
        cleanup.callback(conn.close)
        customer = identify(conn, caller_key) if caller_key is not None else None
        call = LocalCall(Control(conn, key), customer, "en")
        name = os.getenv(
            "DIALOGUE",
            "cascade" if os.getenv("SPEECH") in {"openai", "gnani"} else "rules",
        )
        if name in ("openai", "cascade"):
            call.session.provider = product_writer(
                os.getenv("BV_KB_DSN") or os.environ["DATABASE_URL"]
            )
            call.session.cascade = True
        elif name != "rules":
            raise ValueError("Unknown dialogue provider")
        cleanup.pop_all()
        return call


@app.websocket("/call")
async def call_socket(ws: WebSocket):
    allowed = (
        demo.allows(ws.headers)
        if demo
        else ws.headers.get("origin") == "http://" + ws.headers["host"]
    )
    if not allowed:
        await ws.close()
        return
    await ws.accept()
    try:
        async with demo.admit(ws) if demo else nullcontext():
            await serve_call(ws)
    except Exception as exc:  # noqa: BLE001 - never expose provider diagnostics
        while isinstance(exc, ExceptionGroup):
            exc = exc.exceptions[0]
        if isinstance(exc, WebSocketDisconnect):
            return
        if isinstance(exc, Limit) and demo:
            code = 4429
        elif isinstance(exc, AccessDenied):
            code = 4403
        else:
            code = 1013 if isinstance(exc, StreamFailure) else 1011
            logging.getLogger(__name__).error(
                "SIMULATED speech socket closed: %s", type(exc).__name__
            )
        with suppress(Exception):
            await ws.close(code)


async def serve_call(ws):
    call = None
    try:
        if demo and speech_mode() in {"gnani", "openai"}:
            from dialogue.budget import check_available
            from voice.openai_speech import ASR_COST

            await asyncio.to_thread(check_available, ASR_COST)
        # Exactly one caller frame, after invitation and before capture. Do
        # not hold the frame or its lookup key in the streaming coroutine.
        async with asyncio.timeout(10):
            caller_key = lookup_key(await ws.receive_text())
        opening = asyncio.create_task(
            asyncio.to_thread(open_call, app.state.key, caller_key)
        )
        del caller_key
        try:
            call = await asyncio.shield(opening)
        except asyncio.CancelledError:
            # A worker cannot be cancelled. Reclaim its private connection on expiry.
            call = await opening
            raise
        asr, tts = app.state.engines
        owned = hasattr(asr, "for_call")
        if owned:
            asr = asr.for_call()
        try:
            await ws.send_json({"type": "admitted"})
            stream = Stream(ws, call, asr, tts)
            try:
                await stream.run()
            finally:
                if stream.early:
                    await stream.early.close()
        finally:
            if owned:
                await asr.close()
    finally:
        if call:
            try:
                provider = getattr(call.session, "provider", None)
                await asyncio.to_thread(call.close)
                if isinstance(provider, Model):
                    await asyncio.to_thread(provider.close)
            finally:
                call.control.conn.close()


@app.get("/web/{name}")
def asset(name: str):
    if name in {
        "phone.js",
        "local.js",
        "live.js",
        "pcm.js",
        "phone.css",
        "landing.css",
        "landing.js",
    }:
        return FileResponse("web/" + name)
    return HTMLResponse("", 404)


@app.get("/assets/{name}")
def landing_asset(name: str):
    if name in {
        "voice.js",
        "grain.svg",
        "preview.css",
        "base.css",
        "previews.js",
        "favicon.svg",
    }:
        return FileResponse("web/assets/" + name)
    return HTMLResponse("", 404)
