"""Replay one existing synthetic turn against the live server on a disposable SIMULATED DB."""

import asyncio
import json
import os
import socket
from pathlib import Path

import uvicorn
from websockets.asyncio.client import connect

from app.live import app
from scripts.callers import identify
from scripts.integration import sandbox


async def replay(port, args):
    db, entry, pcm = args
    count = 0
    async with connect(
        f"ws://127.0.0.1:{port}/call", origin=f"http://127.0.0.1:{port}"
    ) as ws:
        await identify(ws, db, entry)
        await ws.send(json.dumps({"action": "greet", "value": "en"}))
        audio_bytes = 0
        while True:
            greeting = await ws.recv()
            if isinstance(greeting, bytes):
                audio_bytes += len(greeting)
            elif json.loads(greeting)["type"] == "done":
                break
        assert audio_bytes
        for i in range(0, len(pcm) + 32000, 3200):
            await ws.send(pcm[i : i + 3200].ljust(3200, b"\0"))
            await asyncio.sleep(0.1)
        view = None
        greeting_bytes = audio_bytes
        async for msg in ws:
            if isinstance(msg, bytes):
                if view:
                    audio_bytes += len(msg)
            else:
                event = json.loads(msg)
                if event["type"] == "done" and view and audio_bytes > greeting_bytes:
                    return {
                        "provider": os.getenv("SPEECH", "local"),
                        "id": "TC1.02-en",
                        "partials": count,
                        "language": view["language"],
                        "kind": view["kind"],
                        "reply_audio": True,
                        "tts_seconds": audio_bytes / 32000,
                    }
                if event["type"] == "partial" and event["text"]:
                    count += 1
                if event["type"] == "reply":
                    view = event["view"]
    raise RuntimeError("No reply")


async def smoke(sock, audio, *, timeout=60):
    server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="error"))
    task = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        while not server.started and not task.done():
            await asyncio.sleep(0.05)
        if not server.started:
            raise RuntimeError("Startup failed")
        return await asyncio.wait_for(replay(sock.getsockname()[1], audio), timeout)
    finally:
        server.should_exit = True
        await task


if __name__ == "__main__":
    audio = Path("../logs/evidence-02b/tts-kajal-pcm/TC1.02-en.pcm").read_bytes()
    with sandbox() as (db, demo), socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        print(json.dumps(asyncio.run(smoke(sock, (db, demo[0], audio)))))
