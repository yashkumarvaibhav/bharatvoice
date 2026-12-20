"""Real browser, socket, Session, Control and SIMULATED DB. No cloud in CI."""

import asyncio
import json
import os
import secrets
import socket
import subprocess
import threading
import time
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.routing import Mount

from app import admin, live
from control.local import LocalCall
from control.policy import Control, identify, lookup_key
from scripts.callers import fixtures, mobile_for
from scripts.integration import console, sandbox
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
    live.providers = lambda: (fake, fake)
    live.Stock = FakeAcknowledgement
    # The synthetic socket harness owns both sides of local speech. Avoid
    # starting an installed voice while the fake is producing test PCM.
    live.Standby = lambda tasks: None
    live.private_audio = lambda text, language, standby: fake.speak(text, language)
    os.environ["DIALOGUE"] = "rules"
    os.environ["BV_ADMIN_KEY"] = secrets.token_urlsafe(32)
    with (
        sandbox() as (db, demo),
        console(Starlette(routes=[Mount("/admin", app=admin.app)])) as records,
        socket.socket() as sock,
    ):
        # The mock's admin example uses customer 001 after a confirmed block.
        # Exercise the normal verifier and confirmation, then hang up.
        customer = identify(db, lookup_key(mobile_for(db, demo[0])))
        call = LocalCall(Control(db, secrets.token_bytes(32)), customer, "en")
        assert (
            call.step(call.cursor, "turn", "Temporarily block my debit card")["kind"]
            == "verify"
        )
        assert call.step(call.cursor, "verify", demo[0]["code"])["kind"] == "confirm"
        assert call.step(call.cursor, "confirm")["kind"] == "applied"
        call.close()
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(
            uvicorn.Config(live.app, access_log=False, log_level="error")
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]})
        thread.start()
        try:
            while not server.started and thread.is_alive():
                time.sleep(0.02)
            callers = fixtures(db, demo)
            child = subprocess.run(
                [
                    "node",
                    "scripts/live_check.js",
                    str(sock.getsockname()[1]),
                    records + "admin/",
                ],
                input=json.dumps(callers),
                capture_output=True,
                check=False,
                text=True,
            )
            if child.returncode:
                diagnostic = child.stderr.replace(
                    os.environ["BV_ADMIN_KEY"], "REDACTED"
                )
                for row in callers:
                    for key in ("mobile", "code"):
                        diagnostic = diagnostic.replace(row[key], "REDACTED")
                raise RuntimeError(diagnostic)
            timings = json.loads(child.stdout)
            assert db.execute(
                "SELECT count(*) FROM card_write WHERE action='disable_ecom'"
            ).fetchone() == (len(timings),)
            assert fake.turns == 2 * len(timings) and fake.cancelled >= len(timings)
            if os.getenv("TIMINGS") == "1":
                Path("docs/reports/04c-barge.json").write_text(
                    json.dumps(timings, indent=2) + "\n"
                )
        finally:
            server.should_exit = True
            thread.join()


if __name__ == "__main__":
    run()
