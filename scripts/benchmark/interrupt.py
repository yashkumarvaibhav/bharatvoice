"""Cut into real Stream playback. SIMULATED callers only. No provider calls without --paid."""

import argparse
import asyncio
import audioop
import json
import re
import unicodedata
from pathlib import Path
from secrets import token_bytes
from time import monotonic

from app.live import Stream
from control.local import LocalCall
from control.policy import Control
from dialogue.session import redact
from scripts.integration import sandbox
from voice import routing
from voice.gnani import GnaniSynthesiser
from voice.offline import Stock
from voice.providers import Transcript

DEFAULT = Path("bench/eval-02d/interrupt.jsonl")


def scenarios(path):
    seen = set()
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if (
            not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", row["id"])
            or row["id"] in seen
            or row["language"] not in routing.DEFAULTS
            or type(row.get("verified", False)) is not bool
        ):
            raise ValueError("Invalid scenario")
        seen.add(row["id"])
        texts = [row["utterance"]]
        for cut in [row, *row.get("additional", [])]:
            if (
                type(cut["cut_in_ms"]) is not int
                or not 0 <= cut["cut_in_ms"] <= 30000
                or type(cut.get("explicit_stop", False)) is not bool
                or type(cut.get("pause_ms", 0)) is not int
                or not 0 <= cut.get("pause_ms", 0) <= 30000
            ):
                raise ValueError("Invalid cut")
            texts.append(cut["follow_up"])
        for text in texts:
            if (
                not text.strip()
                or len(text) > 350
                or redact(text)
                != unicodedata.normalize("NFKC", text).casefold().strip()
            ):
                raise ValueError("Unsafe or overlong synthetic input")
        yield row


class Scripted:
    """Offline transport control. Still consume the real TTS/endpoint frames."""

    async def listen(self, chunks):
        async for _ in chunks:
            pass
        yield self.reference


class Playback:
    """Loopback socket sink. Flush the modelled PCM queue on the live stop event."""

    def __init__(self):
        self.until = 0
        self.cut = None
        self.stopped = None
        self.first = asyncio.Event()
        self.reply = False
        self.views = []
        self.pcm_replies = 0

    async def send_json(self, event):
        if event["type"] == "stop":
            self.until = 0
            self.reply = False
            if self.cut and self.stopped is None:
                self.stopped = monotonic()
        elif event["type"] == "reply":
            self.reply = True
            if event["view"]:
                self.views.append(event["view"]["text"])
        elif event["type"] == "ack":
            self.reply = False

    async def send_bytes(self, pcm):
        if self.reply and pcm:
            self.until = max(monotonic(), self.until) + len(pcm) / 32000
            if not self.first.is_set():
                self.started = monotonic()
                self.first.set()
            self.pcm_replies += 1


async def synth(engine, text, lang):
    data = b"".join([p async for p in engine.speak(text, lang)])
    frames = [data[i : i + 3200].ljust(3200, b"\0") for i in range(0, len(data), 3200)]
    loud = [i for i, f in enumerate(frames) if audioop.rms(f, 2) > 400]
    if not loud or len(frames) > 285:
        raise ValueError("Invalid utterance")
    return frames[loud[0] : loud[-1] + 1] + [bytes(3200)] * 15


async def feed(stream, frames, text, lang):
    if isinstance(stream.asr, Scripted):
        stream.asr.reference = Transcript(text, lang, True)
    start = monotonic()
    for n, frame in enumerate(frames, 1):
        await asyncio.sleep(max(0, start + n * 0.1 - monotonic()))
        await stream.frame(frame)


def pending(db, call):
    return db.execute(
        "SELECT count(*) FROM pending_action WHERE call_id=%s", (call.ids["call_id"],)
    ).fetchone()[0]


async def play(db, entry, row, paid, tts):
    lang = row["language"]
    caller = GnaniSynthesiser() if paid else Stock()
    initial = await synth(caller, row["utterance"], lang)
    cuts = [row, *row.get("additional", [])]
    follow = [await synth(caller, cut["follow_up"], lang) for cut in cuts]
    asr = routing.RoutedRecogniser(tts.routes) if paid else Scripted()
    call = LocalCall(Control(db, token_bytes(32)), entry["customer_id"], lang)
    sink = Playback()
    try:
        if row.get("verified"):
            # Silent setup via the normal verifier. No code enters the scenario or PCM.
            call.step(call.cursor, "turn", "What is my balance?")
            call.step(call.cursor, "verify", entry["code"])
            if not call.proof:
                raise RuntimeError("SIMULATED setup failed")
            call.session.language = lang
        stream = Stream(sink, call, asr, tts)
        async with asyncio.timeout(90), asyncio.TaskGroup() as stream.tasks:
            sending = stream.tasks.create_task(
                feed(stream, initial, row["utterance"], lang)
            )
            observations = []
            for cut, audio in zip(cuts, follow, strict=True):
                await sink.first.wait()
                await asyncio.sleep(
                    max(0, sink.started + cut["cut_in_ms"] / 1000 - monotonic())
                )
                sending.cancel()
                await asyncio.gather(sending, return_exceptions=True)
                before = pending(db, call)
                phase = call.phase
                sink.cut = monotonic()
                active = sink.until > sink.cut
                sink.stopped = None
                explicit = stream.paused or cut.get("explicit_stop", False)
                if explicit:
                    # A keypad phase never accepts PCM. Use the phone's stop event.
                    await stream.event({"action": "stop"})
                    if cut.get("pause_ms"):
                        await asyncio.sleep(cut["pause_ms"] / 1000)
                started = sink.started
                # Ignore in-flight PCM from the previous reply while the first
                # follow-up frame is captured. Only a fresh reply can arm playback.
                sink.reply = False
                sink.first.clear()
                sink.pcm_replies = 0
                start_views = len(sink.views)
                sending = stream.tasks.create_task(
                    feed(stream, audio, cut["follow_up"], lang)
                )
                await sink.first.wait()
                if sink.stopped is None:
                    raise RuntimeError("Missing stop")
                observations.append(
                    {
                        "phase_at_cut": phase,
                        "cut_in_ms": cut["cut_in_ms"],
                        "actual_cut_ms": round((sink.cut - started) * 1000, 2),
                        "active_at_cut": active,
                        "explicit_stop": explicit,
                        "stop_ms": round((sink.stopped - sink.cut) * 1000, 2)
                        if active
                        else None,
                        "pending_before": before,
                        "pending_after": pending(db, call),
                        "next": sink.views[-1] if sink.views[start_views:] else None,
                        "return_offered": call.session.return_offered,
                    }
                )
            await sending
            await stream.input
            await stream.output
        writes = db.execute("SELECT count(*) FROM card_write").fetchone()[0]
        if not sink.pcm_replies or not sink.views[start_views:]:
            raise RuntimeError("Missing follow-up audio")
        observations[-1].update(
            next=sink.views[-1],
            pending_after=pending(db, call),
            return_offered=call.session.return_offered,
        )
        return {
            "id": row["id"],
            "language": lang,
            "mode": "paid speech" if paid else "offline scripted ASR",
            "bank": "SIMULATED",
            "dialogue": "rules",
            **observations[0],
            "additional": observations[1:],
            "writes": writes,
            "no_action_ran": writes == 0,
            "routes": tts.routes if paid else None,
        }
    finally:
        call.close()
        if paid:
            await asr.close()


async def run(path, paid):
    rows = list(scenarios(path))
    if not rows:
        raise ValueError("Empty scenario file")
    tts = routing.providers()[1] if paid else Stock()
    try:
        with sandbox() as (db, entries):
            for row in rows:
                result = await play(db, entries[0], row, paid, tts)
                print(json.dumps(result, ensure_ascii=False), flush=True)
                if result["writes"]:
                    raise RuntimeError("Unexpected SIMULATED write")
    finally:
        if paid:
            await tts.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT)
    parser.add_argument("--paid", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(run(args.path, args.paid))
    except Exception as exc:  # noqa: BLE001 - never print provider details
        while isinstance(exc, ExceptionGroup):
            exc = exc.exceptions[0]
        raise SystemExit("Stopped: " + type(exc).__name__) from None


if __name__ == "__main__":
    main()
