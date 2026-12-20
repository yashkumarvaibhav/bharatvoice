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
from dialogue import budget, ledger, prompt_cache
from dialogue.answers import approved


def application():
    os.environ["BV_HOSTED"] = "1"
    from app import admin, live

    speech = live.speech_mode()
    if not live.demo or speech not in {"fake", "gnani"} or not approved():
        raise RuntimeError("Invalid demo configuration")
    if speech == "gnani":
        from voice.openai_speech import headers

        if not os.environ.get("GNANI_API_KEY", "").strip():
            raise RuntimeError("Gnani credential missing")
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
    if admin.admin_key():
        live.app.mount("/admin", admin.app)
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
        if record.name == ledger.LOG.name:
            table = getattr(record, "ledger_table", None)
            if table in ("speech", "charges"):
                return f"SIMULATED service {record.levelname} recovered {table} ledger"
        # This is the sole numeric exception to the level-only allowlist.
        # Never interpolate a log message, arbitrary extra field or exception.
        if record.name == prompt_cache.LOG.name:
            ratio = getattr(record, "cache_ratio", None)
            rolling = getattr(record, "cache_ratio_10", None)
            if type(ratio) is float and 0 <= ratio <= 1:
                recent = (
                    f"{rolling:.6f}"
                    if type(rolling) is float and 0 <= rolling <= 1
                    else "pending"
                )
                return f"SIMULATED service {record.levelname} OpenAI KB cache_ratio={ratio:.6f} cache_ratio_10={recent}"
        # Includes server exceptions, WebSocket handshake errors and HTTP clients.
        return f"SIMULATED service {record.levelname}"


if __name__ == "__main__":
    handler = logging.StreamHandler()
    handler.setFormatter(SafeLog())
    logging.basicConfig(level=logging.WARNING, handlers=[handler], force=True)
    prompt_cache.LOG.setLevel(logging.INFO)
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
