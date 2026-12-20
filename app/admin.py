"""Read-only SIMULATED bank viewer with separate short-lived sessions."""

import hmac
import json
import os
import secrets
from collections import OrderedDict
from pathlib import Path
from time import monotonic

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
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


# One serving process. Store only keyed digests, never bearer tokens. Rotating
# the configured credential invalidates all sessions without a database write.
COOKIE = "__Secure-bv-records"
TTL = 600
sessions: OrderedDict[bytes, float] = OrderedDict()


def digest(key, value):
    return hmac.digest(key.encode(), value.encode(), "sha256")


@app.middleware("http")
async def authenticate(request, call_next):
    key = admin_key()
    path = request.scope["path"].removeprefix(request.scope["root_path"])
    if key is None:
        response = error(503)
    else:
        sid = digest(key, request.cookies.get(COOKIE, ""))
        request.state.session = sid
        request.state.signed_in = sessions.get(sid, 0) > monotonic()
        if request.method == "POST" and path in {"/login", "/logout"}:
            # Same-origin JSON fetch only. The TLS edge forwards the original
            # Host but the socket between the edge and this app is plain HTTP.
            host = request.headers.get("host", "")
            origins = {"https://" + host}
            if request.url.hostname in {"localhost", "127.0.0.1"}:
                origins.add("http://" + host)
            if (
                request.headers.get("origin") not in origins
                or request.headers.get("content-type") != "application/json"
                or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
            ):
                response = error(403)
            else:
                response = await call_next(request)
        elif request.method != "GET":
            response = error(405)
        elif path in {"/", "/admin.css", "/login.js"} or request.state.signed_in:
            response = await call_next(request)
        else:
            response = error(401)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
        }
    )
    return response


@app.post("/login")
async def login(request: Request):
    # Parse locally so a validation error cannot reflect submitted fields.
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 4096:
            return error(413)
        body.extend(chunk)
    key = admin_key()
    try:
        data = json.loads(body)
        valid = (
            key
            and isinstance(data, dict)
            and data.keys() == {"user", "password"}
            and isinstance(data["user"], str)
            and isinstance(data["password"], str)
            and hmac.compare_digest(data["user"].encode(), b"admin")
            and hmac.compare_digest(data["password"].encode(), key.encode())
        )
    except (ValueError, RecursionError):
        valid = False
    if not valid:
        return error(401)
    sessions.pop(request.state.session, None)
    now = monotonic()
    while sessions and (len(sessions) >= 128 or next(iter(sessions.values())) <= now):
        sessions.popitem(last=False)
    value = secrets.token_urlsafe(32)
    sessions[digest(key, value)] = now + TTL
    response = Response(status_code=204)
    response.set_cookie(
        COOKIE,
        value,
        max_age=TTL,
        path="/admin/",
        secure=True,
        httponly=True,
        samesite="strict",
    )
    return response


@app.post("/logout")
async def logout(request: Request):
    sessions.pop(request.state.session, None)
    response = Response(status_code=204)
    response.delete_cookie(
        COOKIE, path="/admin/", secure=True, httponly=True, samesite="strict"
    )
    return response


@app.get("/")
def home(request: Request):
    return FileResponse(
        WEB / ("admin.html" if request.state.signed_in else "login.html")
    )


@app.get("/admin.css")
def stylesheet():
    return FileResponse(WEB / "admin.css")


@app.get("/login.js")
def login_script():
    return FileResponse(WEB / "login.js")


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
