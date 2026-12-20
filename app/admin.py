"""Read-only SIMULATED bank viewer with separate Basic authentication."""

import base64
import hmac
import os
from pathlib import Path

import psycopg
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from control.policy import admin_records

WEB = Path(__file__).resolve().parents[1] / "web"
app = FastAPI(openapi_url=None, redirect_slashes=False)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=[
        "localhost",
        "127.0.0.1",
        os.getenv("SITE", "bharatvoice.yashkumarvaibhav.in").split(":")[0],
    ],
    www_redirect=False,
)


def error(status):
    return JSONResponse(
        {"bank": "SIMULATED", "status": "unavailable"}, status_code=status
    )


def admin_key():
    token = os.getenv("BV_ADMIN_KEY", "")
    if len(token) < 32 or token in (
        os.getenv("DEMO_ACCESS_CODE"),
        os.getenv("KEYPAD_KEY"),
        os.getenv("HMAC_KEY"),
    ):
        return None
    return token


@app.middleware("http")
async def authenticate(request, call_next):
    token = admin_key()
    if token is None:
        response = error(503)
    elif not hmac.compare_digest(
        request.headers.get("Authorization", "").encode(),
        b"Basic " + base64.b64encode(b"admin:" + token.encode()),
    ):
        response = error(401)
        response.headers["WWW-Authenticate"] = 'Basic realm="SIMULATED bank records"'
    elif request.method != "GET":
        response = error(405)
    else:
        response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
        }
    )
    return response


@app.get("/")
def home():
    return FileResponse(WEB / "admin.html")


@app.get("/admin.css")
def stylesheet():
    return FileResponse(WEB / "admin.css")


@app.get("/admin.js")
def javascript():
    return FileResponse(WEB / "admin.js")


def _read(number):
    try:
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3) as conn:
            return admin_records(conn, number) or error(404)
    except (psycopg.Error, KeyError, ValueError):
        return error(503)


@app.get("/customers")
def customers():
    return _read(None)


@app.get("/records/{number}")
def records(number: str):
    if not (
        number.isascii() and number.isdigit() and 1 <= len(number) <= 3 and int(number)
    ):
        return error(404)
    return _read(int(number))
