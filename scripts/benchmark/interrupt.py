"""Cut into real Stream playback. SIMULATED callers only. No provider calls without --paid."""

import argparse
import asyncio
import audioop
import fcntl
import json
import os
import re
import sys
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from secrets import token_bytes
from time import monotonic
from unittest.mock import patch

import httpx
import psycopg

from app.live import Stream, open_call
from bank.caller import lookup_key
from control.local import LocalCall
from control.policy import Control
from dialogue import budget
from dialogue.session import redact
from kb.compact import check_index
from scripts.callers import mobile_for
from scripts.integration import sandbox
from voice import routing, speech_usage
from voice.gnani import GnaniSynthesiser
from voice.offline import Stock
from voice.providers import Transcript

DEFAULT = Path("bench/eval-02d/interrupt.jsonl")
STATE = Path.home() / ".local/state/bharatvoice/02d-fix2"
ALLOWANCE = ("02d-fix2", 20_000_000_000)


def configure_paid():
    if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        raise RuntimeError("Cloud disabled in CI")
    if not os.getenv("GNANI_API_KEY", "").strip():
        raise ValueError("Missing Gnani credential")
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    total = min(5, int(os.getenv("TOTAL_CENTS", "5")))
    daily = min(total, int(os.getenv("DAILY_CENTS", "5")))
    budget.configure_demo(STATE / "demo.sqlite3", daily, total)
    budget.check_available(1)


def spend():
    with speech_usage.ledger() as db:
        speech = dict(
            db.execute(
                "SELECT provider,sum(cost) FROM speech WHERE scope=? GROUP BY provider",
                (ALLOWANCE[0],),
            )
        )
    charges = budget.totals()
    return {
        "gnani_speech_credits": speech.get("gnani", 0),
        "openai_speech_usd": speech.get("openai", 0),
        "writer_usd": sum(
            c for _, stage, _, c, *_ in charges if stage.startswith("writer")
        ),
        "other_text_usd": sum(
            c
            for _, stage, _, c, *_ in charges
            if stage not in {"asr", "tts"} and not stage.startswith("writer")
        ),
    }


@contextmanager
def paid_run():
    configure_paid()
    # Only one invocation may measure deltas in this persistent harness budget.
    with (STATE / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        before = spend()
        token = speech_usage.allowance.set(ALLOWANCE)
        try:
            yield
        finally:
            speech_usage.allowance.reset(token)
            delta = {k: (v - before[k]) / 1e9 for k, v in spend().items()}
            print(json.dumps({"run_spend": delta}), file=sys.stderr, flush=True)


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
            if "rapid" in cut:
                rapid = cut["rapid"]
                gap = rapid["after_ms"]
                if type(gap) is not int or gap % 100 or not 100 <= gap <= 1200:
                    raise ValueError("Invalid onset interval")
                texts.append(rapid["follow_up"])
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


async def feed_rapid(stream, frames, cut, lang, timing):
    rapid = cut["rapid"]
    split = rapid["after_ms"] // 100
    start = monotonic()
    await feed(stream, frames[:split], cut["follow_up"], lang)
    timing["second_onset_ms"] = round(1000 * (monotonic() - start), 2)
    await feed(stream, frames[split:], rapid["follow_up"], lang)


def pending(db, call):
    return db.execute(
        "SELECT count(*) FROM pending_action WHERE call_id=%s", (call.ids["call_id"],)
    ).fetchone()[0]


async def play(db, entry, row, paid, tts, dialogue="rules"):
    lang = row["language"]
    caller = GnaniSynthesiser() if paid else Stock()
    initial = await synth(caller, row["utterance"], lang)
    cuts = [row, *row.get("additional", [])]
    follow = []
    for cut in cuts:
        frames = await synth(caller, cut["follow_up"], lang)
        if "rapid" in cut:
            # A second onset during capture, independent of first reply PCM.
            # Trim only the 15 synthetic silence frames, never caller speech.
            n = cut["rapid"]["after_ms"] // 100
            if len(frames) - 15 > n:
                raise ValueError("Overlapping caller speech")
            frames = frames[:n] + await synth(caller, cut["rapid"]["follow_up"], lang)
        follow.append(frames)
    asr = routing.RoutedRecogniser(tts.routes) if paid else Scripted()
    product = dialogue == "product"
    if product:
        identity = lookup_key(mobile_for(db, entry)) if entry is not None else None
        call = open_call(token_bytes(32), identity)
        db = call.control.conn
        call.session.language = lang
    else:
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
        async with asyncio.TaskGroup() as stream.tasks:
            sending = stream.tasks.create_task(
                feed(stream, initial, row["utterance"], lang)
            )
            observations = []
            start_views = 0
            for cut, audio in zip(cuts, follow, strict=True):
                await sink.first.wait()
                await asyncio.sleep(
                    max(0, sink.started + cut["cut_in_ms"] / 1000 - monotonic())
                )
                sending.cancel()
                await asyncio.gather(sending, return_exceptions=True)
                if observations and sink.views[start_views:]:
                    # Checked claims can start before their final view arrives.
                    observations[-1]["next"] = sink.views[-1]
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
                timing = {}
                if "rapid" in cut:
                    sending = stream.tasks.create_task(
                        feed_rapid(stream, audio, cut, lang, timing)
                    )
                else:
                    sending = stream.tasks.create_task(
                        feed(stream, audio, cut["follow_up"], lang)
                    )
                await sink.first.wait()
                if sink.stopped is None:
                    raise RuntimeError("Missing stop")
                observations.append(
                    {
                        **timing,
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
        if (
            not sink.pcm_replies
            or not sink.views[start_views:]
            or not sink.views[-1].strip()
        ):
            raise RuntimeError("Missing follow-up audio")
        observations[-1].update(
            next=sink.views[-1],
            pcm_chunks=sink.pcm_replies,
            pending_after=pending(db, call),
            return_offered=call.session.return_offered,
        )
        return {
            "id": row["id"],
            "language": lang,
            "mode": "paid speech" if paid else "offline scripted ASR",
            "bank": "SIMULATED",
            "dialogue": dialogue,
            "writers": [
                {"model": sample["model"], "status": sample["status"]}
                for sample in call.session.provider.samples
                if sample.get("stage") == "writer"
            ]
            if product
            else [],
            **observations[0],
            "additional": observations[1:],
            "writes": writes,
            "no_action_ran": writes == 0,
            "routes": tts.routes if paid else None,
        }
    finally:
        # A timed-out to_thread worker may still own the call lock.
        provider = call.session.provider if product else None
        try:
            await asyncio.to_thread(call.close)
        finally:
            if product:
                db.close()
                await asyncio.to_thread(provider.close)
            if paid:
                await asr.close()


def timed_out(exc):
    # Stream and provider TaskGroups can wrap a socket timeout more than once.
    if isinstance(exc, BaseExceptionGroup):
        return all(timed_out(child) for child in exc.exceptions)
    return isinstance(exc, (TimeoutError, httpx.TimeoutException))


async def scenario(db, entry, row, paid, tts, dialogue):
    for attempt in range(1, 4):
        try:
            # Includes caller synthesis and waiting for the first live reply.
            async with asyncio.timeout(90):
                result = await play(db, entry, row, paid, tts, dialogue)
            return result | {"attempts": attempt}
        except Exception as exc:
            if not timed_out(exc):
                raise
            # Never replay a potentially committed operation.
            writes = db.execute("SELECT count(*) FROM card_write").fetchone()[0]
            if writes or attempt == 3:
                return {
                    "id": row["id"],
                    "language": row["language"],
                    "dialogue": dialogue,
                    "bank": "SIMULATED",
                    "attempts": attempt,
                    "error": "provider_timeout",
                    "writes": writes,
                    "no_action_ran": not writes,
                    "stop_ms": None,
                    "next": None,
                    "return_offered": None,
                }
            await asyncio.sleep(0.5 * attempt)


async def run(path, paid, dialogue="rules"):
    rows = list(scenarios(path))
    if not rows:
        raise ValueError("Empty scenario file")
    if dialogue == "product" and not paid:
        raise ValueError("Product dialogue requires --paid")
    if paid:
        with paid_run():
            await execute(rows, paid, dialogue)
    else:
        await execute(rows, paid, dialogue)


async def execute(rows, paid, dialogue):
    settings = {}
    if dialogue == "product":
        # Resolve the public index before sandbox() switches search_path.
        dsn = os.getenv("BV_KB_DSN") or os.environ["DATABASE_URL"]
        with psycopg.connect(dsn, connect_timeout=3) as index:
            check_index(index)
        settings = {"DIALOGUE": "cascade", "BV_KB_DSN": dsn}
    tts = routing.providers()[1] if paid else Stock()
    try:
        with patch.dict(os.environ, settings), sandbox() as (db, entries):
            for row in rows:
                result = await scenario(db, entries[0], row, paid, tts, dialogue)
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
    parser.add_argument("--dialogue", choices=["rules", "product"], default="rules")
    args = parser.parse_args()
    if args.dialogue == "product" and not args.paid:
        parser.error("product dialogue requires --paid")
    try:
        asyncio.run(run(args.path, args.paid, args.dialogue))
    except Exception as exc:  # noqa: BLE001 - never print provider details
        while isinstance(exc, ExceptionGroup):
            exc = exc.exceptions[0]
        raise SystemExit("Stopped: " + type(exc).__name__) from None


if __name__ == "__main__":
    main()
