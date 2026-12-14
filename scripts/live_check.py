"""Real browser, socket, Session, Control and SIMULATED DB. No cloud in CI."""

import asyncio
import json
import os
import socket
import subprocess
import threading
import time
from pathlib import Path

import uvicorn

from app import live
from scripts.integration import sandbox
from voice.providers import Transcript


class Fake:
    def __init__(self):
        self.turns = self.cancelled = 0

    async def listen(self, chunks):
        self.turns += 1
        async for chunk in chunks:
            assert len(chunk) == 3200
            yield Transcript("do not block my card", "en", False)
        text = (
            "temporarily block debit card"
            if self.turns % 2
            else "Only disable online payments, keep ATM active"
        )
        yield Transcript(text, "en", True)

    async def speak(self, text, language):
        try:
            for _ in range(100):
                yield b"\x80\x20\x80\xdf" * 800
                await asyncio.sleep(0.08)
        except asyncio.CancelledError:
            self.cancelled += 1
            raise


class FakeAcknowledgement:
    async def speak(self, text, language):
        yield b"\x80\x20\x80\xdf" * 800


def run():
    fake = Fake()
    capture = os.getenv("CAPTURE") == "1"
    live.providers = lambda: (fake, fake)
    live.Stock = FakeAcknowledgement
    os.environ["DIALOGUE"] = "rules"
    with sandbox() as (db, demo), socket.socket() as sock:
        original = live.open_call

        def reset(key):
            db.execute(
                "UPDATE card_controls SET block_state='UNBLOCKED',atm=true,ecom=true,pos=true"
            )
            return original(key)

        live.open_call = reset
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(
            uvicorn.Config(live.app, access_log=False, log_level="error")
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]})
        thread.start()
        try:
            while not server.started and thread.is_alive():
                time.sleep(0.02)
            child = subprocess.run(
                ["node", "scripts/live_check.js", str(sock.getsockname()[1])],
                input=demo[0]["code"],
                capture_output=True,
                check=False,
                text=True,
            )
            if child.returncode:
                raise RuntimeError(child.stderr.replace(demo[0]["code"], "REDACTED"))
            timings = json.loads(child.stdout)
            assert db.execute(
                "SELECT count(*) FROM card_write WHERE action='disable_ecom'"
            ).fetchone() == (len(timings),)
            assert fake.turns == 2 * len(timings) and fake.cancelled >= len(timings)
            if capture or os.getenv("TIMINGS") == "1":
                Path("docs/reports/04c-barge.json").write_text(
                    json.dumps(timings, indent=2) + "\n"
                )
        finally:
            live.open_call = original
            server.should_exit = True
            thread.join()


if __name__ == "__main__":
    run()
