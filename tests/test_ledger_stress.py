"""SIMULATED Hinglish calls. Increase BV_LEDGER_CALLS for a longer local run."""

import asyncio
import os
import sqlite3
import sys
from contextlib import closing
from threading import Event

import pytest

from app.live import Stream
from dialogue import budget
from voice import private, speech_usage
from voice.providers import Transcript


class Phone:
    phase = "read"

    def __init__(self):
        self.playing = asyncio.Event()
        self.interrupted = False

    async def send_json(self, message):
        if message["type"] == "stop" and message["listening"]:
            self.interrupted = True

    async def send_bytes(self, pcm):
        assert pcm and not self.interrupted
        self.playing.set()
        await asyncio.Future()  # barge in while the first buffer is in flight

    async def listen(self, frames):
        async for frame in frames:
            assert frame
            yield Transcript("SIMULATED", "hinglish", False)


def test_protected_barge_in_with_concurrent_spend(tmp_path, monkeypatch):
    for name in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(speech_usage, "PATH", tmp_path / "02d.sqlite3")
    monkeypatch.setattr(budget, "PATH", tmp_path / "demo.sqlite3")
    monkeypatch.setattr(budget, "DEMO_CAPS", None)
    budget.configure_demo(budget.PATH, 100, 200)
    count = int(os.getenv("BV_LEDGER_CALLS", "8"))
    assert count > 0

    if not (private.directory() / "piper").is_file():
        monkeypatch.setattr(
            private,
            "command",
            lambda _: [
                sys.executable,
                "-c",
                "import sys; sys.stdin.read()\nwhile True: sys.stdout.buffer.write(bytes(8192))",
            ],
        )

    children = []
    spawn = asyncio.create_subprocess_exec

    async def watch(*args, **kwargs):
        proc = await spawn(*args, **kwargs)
        children.append(proc)
        return proc

    def forbidden(*args):
        pytest.fail("subprocess failed and attempted stock fallback")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", watch)
    monkeypatch.setattr(private.Stock, "speak", forbidden)

    def charge(opened, release):
        writer = budget.reserve("openai", "writer", 10_000)
        asr = speech_usage.reserve("openai", "asr", 32_000)
        speech_usage.finish_tts(speech_usage.reserve("gnani", "tts", 10))
        # Keep both files open across the actual child cleanup.
        with speech_usage.ledger(shared=True) as db:
            opened()
            assert release.wait(10)
            db.execute("SELECT count(*) FROM demo.charges").fetchone()
        speech_usage.finish_asr(asr, 3200)
        budget.settle(writer, 1, 1)

    async def call():
        phone = Phone()
        stream = Stream(phone, phone, phone, None)
        loop = asyncio.get_running_loop()
        opened, release = asyncio.Event(), Event()
        async with asyncio.timeout(30), asyncio.TaskGroup() as stream.tasks:
            await stream.reply(
                {"kind": "read", "language": "hinglish", "text": "Aapki EMI due hai."}
            )
            await phone.playing.wait()
            stream.tasks.create_task(
                asyncio.to_thread(
                    charge, lambda: loop.call_soon_threadsafe(opened.set), release
                )
            )
            try:
                await opened.wait()
                playback = stream.output
                await stream.frame(b"\xff\x1f" * 1600)
                await stream.event({"action": "mute"})
                await asyncio.gather(playback, return_exceptions=True)
                assert playback.cancelled() and phone.interrupted
            finally:
                release.set()

    async def run():
        for start in range(0, count, 2):
            await asyncio.gather(*(call() for _ in range(min(2, count - start))))

    asyncio.run(run())
    assert len(children) == count
    assert all(
        proc.returncode is not None and proc.stdout.at_eof() for proc in children
    )
    # Bypass recovery and page caches. A silently repaired file also fails.
    assert not list(tmp_path.glob("*.damaged-*"))
    for path, table in ((speech_usage.PATH, "speech"), (budget.PATH, "charges")):
        assert path.read_bytes()[:16] == b"SQLite format 3\x00"
        with closing(sqlite3.connect(path)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone() == (
                2 * count,
            )
            asr = speech_usage.price("openai", "asr", 3200)
            other = (
                speech_usage.price("gnani", "tts", 10) if table == "speech" else 5250
            )
            assert db.execute(f"SELECT sum(cost) FROM {table}").fetchone() == (
                count * (asr + other),
            )
