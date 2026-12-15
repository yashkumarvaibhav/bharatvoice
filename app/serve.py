"""Production entrypoint. Route by the actual listening socket, never a header."""

import logging
import os
import socket
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import console, main
from dialogue import budget
from dialogue.answers import approved


def application():
    os.environ["BV_HOSTED"] = "1"
    from app import live

    speech = os.environ["SPEECH"]
    if not live.demo or speech not in {"fake", "openai"} or not approved():
        raise RuntimeError("Invalid demo configuration")
    if speech == "openai":
        from voice.openai_speech import headers

        headers()
    os.environ["DIALOGUE"] = "rules" if speech == "fake" else "cascade"
    budget.configure_demo(
        Path("/state/demo.sqlite3"),
        int(os.environ["DAILY_CENTS"]),
        int(os.environ["TOTAL_CENTS"]),
    )
    main.app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"]
    )
    main.app.mount("/", console.app)

    @asynccontextmanager
    async def startup(app):
        async with main.lifespan(main.app), live.lifespan(live.app):
            yield

    lifecycle = Starlette(lifespan=startup)

    async def dispatch(scope, receive, send):
        if scope["type"] == "lifespan":
            return await lifecycle(scope, receive, send)
        target = {8000: live.app, 8011: main.app}[scope["server"][1]]
        await target(scope, receive, send)

    return dispatch


class SafeLog(logging.Formatter):
    def format(self, record):
        # Includes server exceptions, WebSocket handshake errors and HTTP clients.
        return f"SIMULATED service {record.levelname}"


if __name__ == "__main__":
    handler = logging.StreamHandler()
    handler.setFormatter(SafeLog())
    logging.basicConfig(level=logging.WARNING, handlers=[handler], force=True)
    config = uvicorn.Config(
        application(),
        log_config=None,
        access_log=False,
        server_header=False,
        proxy_headers=False,
        ws_max_size=4096,
        ws_per_message_deflate=False,
        timeout_graceful_shutdown=10,
    )
    with (
        socket.create_server(("", 8000)) as public,
        socket.create_server(("", 8011)) as private,
    ):
        uvicorn.Server(config).run(sockets=[public, private])
