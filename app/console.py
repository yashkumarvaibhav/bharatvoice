"""Local-only SIMULATED agent console. No Control or bank HTTP routes."""

import os
from datetime import UTC
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from psycopg.rows import dict_row
from starlette.middleware.trustedhost import TrustedHostMiddleware

from control.queue import assign

WEB = Path(__file__).resolve().parents[1] / "web"
app = FastAPI(openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def protect(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
    )
    return response


@app.get("/")
def console():
    return FileResponse(WEB / "console.html")


@app.get("/assets/base.css")
def css():
    return FileResponse(WEB / "assets/base.css")


@app.get("/console.js")
def javascript():
    return FileResponse(WEB / "console.js")


def identity(request):
    try:
        return UUID(request.cookies.get("agent", ""))
    except ValueError:
        return None


def error(status):
    return JSONResponse(
        {"queue": "SIMULATED", "status": "unavailable"}, status_code=status
    )


@app.exception_handler(psycopg.Error)
def offline(request, exc):
    return error(503)


def timeline(conn, call):
    events = conn.execute(
        """SELECT occurred_at,event,detail,language,reason,request_id
        FROM audit_event WHERE call_id=%s ORDER BY event_id""",
        (call,),
    ).fetchall()
    refs = {}
    result = []
    for at, event, detail, lang, reason, request in events:
        item = {"at": at.astimezone(UTC).isoformat(), "event": event}
        if detail:
            item["detail"] = detail
        if lang:
            item.update(language=lang, reason=reason)
        if request:
            item["reference"] = refs.setdefault(request, f"R{len(refs) + 1}")
        result.append(item)
    return result


def snapshot(conn, agent):
    with conn.cursor(row_factory=dict_row) as cursor:
        calls = cursor.execute(
            """SELECT e.call_id,t.ticket,t.team,t.summary,t.verified,t.offer_id AS ref,
            e.language,e.reason,t.receipt IS NOT NULL AS received,
            CASE WHEN agent IS NULL THEN 'Waiting' WHEN agent=%s THEN 'Assigned to you'
              ELSE 'Assigned to another agent' END AS assignment
            FROM transfer t JOIN audit_event e ON e.event_id=t.offer_id
            ORDER BY t.offer_id DESC""",
            (agent,),
        ).fetchall()
        report = cursor.execute(
            "SELECT * FROM journey_report ORDER BY unresolved DESC,language,reason"
        ).fetchall()
    for call in calls:
        call["events"] = timeline(conn, call.pop("call_id"))
    return {"queue": "SIMULATED", "calls": calls, "report": report}


@app.get("/queue")
def queue(request: Request, response: Response):
    agent = identity(request) or uuid4()
    response.set_cookie("agent", str(agent), httponly=True, samesite="strict")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        return snapshot(conn, agent)


@app.post("/queue/{ticket}/{action}")
def change(request: Request, ticket: str, action: str):
    agent = identity(request)
    if not agent or request.headers.get("X-Console") != "1":
        return error(403)
    try:
        key = UUID(ticket)
    except ValueError:
        return error(400)
    if action not in ("claim", "release"):
        return error(400)
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        if not assign(conn, key, agent, release=action == "release"):
            return error(409)
    return {"queue": "SIMULATED", "status": "updated"}
