"""Replay one existing synthetic turn against the live server on a disposable SIMULATED DB."""

import asyncio
import json
import os
import socket
import threading
import time
from pathlib import Path

import uvicorn
from websockets.asyncio.client import connect

from app.live import app
from scripts.integration import sandbox


async def replay(port, pcm):
    count = 0
    async with connect(
        f"ws://127.0.0.1:{port}/call", origin=f"http://127.0.0.1:{port}"
    ) as ws:
        await ws.send(json.dumps({"action": "greet", "value": "en"}))
        while not isinstance(await ws.recv(), bytes):
            pass
        for i in range(0, len(pcm) + 22400, 3200):
            await ws.send(pcm[i : i + 3200].ljust(3200, b"\0"))
            await asyncio.sleep(0.1)
        view = None
        async for msg in ws:
            if isinstance(msg, bytes):
                if view and len(msg):
                    return {
                        "provider": os.getenv("SPEECH", "local"),
                        "id": "TC1.02-en",
                        "partials": count,
                        "language": view["language"],
                        "kind": view["kind"],
                        "reply_audio": True,
                    }
            else:
                event = json.loads(msg)
                if event["type"] == "partial" and event["text"]:
                    count += 1
                if event["type"] == "reply":
                    view = event["view"]
    raise RuntimeError("No reply")


if __name__ == "__main__":
    audio = Path("../logs/evidence-02b/tts-kajal-pcm/TC1.02-en.pcm").read_bytes()
    with sandbox(), socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(
            uvicorn.Config(app, access_log=False, log_level="error")
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]})
        thread.start()
        try:
            while not server.started and thread.is_alive():
                time.sleep(0.05)
            if not server.started:
                raise RuntimeError("Startup failed")
            print(
                json.dumps(
                    asyncio.run(
                        asyncio.wait_for(replay(sock.getsockname()[1], audio), 120)
                    )
                )
            )
        finally:
            server.should_exit = True
            thread.join()
