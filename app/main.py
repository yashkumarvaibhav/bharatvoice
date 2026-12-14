"""Internal SIMULATED API. Only the trusted keypad adapter can verify or confirm."""

import hmac
import os
from contextlib import asynccontextmanager
from uuid import UUID

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException

from app.contracts import Confirmation, Keypad, Proposal, result
from control.policy import Control


@asynccontextmanager
async def lifespan(app):
    signing = os.environ["HMAC_KEY"].encode()
    keypad = os.environ["KEYPAD_KEY"].encode()
    if min(len(signing), len(keypad)) < 32 or signing == keypad:
        raise RuntimeError(
            "Set independent signing and keypad keys of at least 32 bytes"
        )
    app.state.keys = signing, keypad
    app.state.database = os.environ["DATABASE_URL"]
    yield


app = FastAPI(
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    redirect_slashes=False,
    lifespan=lifespan,
)


@app.get("/healthz")
def health():
    return {"status": "ok", "bank": "SIMULATED"}


def _dispatch(request, call_id, body, model):
    signing, keypad = app.state.keys
    with psycopg.connect(app.state.database, autocommit=True) as conn:
        service = Control(conn, signing)
        if model != Proposal and not hmac.compare_digest(
            keypad, request.headers.get("X-Keypad-Key", "").encode()
        ):
            return service.deny_channel(call_id)
        try:
            event = model(call_id=call_id, **body)
        except (TypeError, ValidationError):
            return service.reject(call_id, model.__name__.lower())
        signature = request.headers.get("X-Verification")
        if model == Keypad:
            return service.keypad(event)
        if model == Confirmation:
            return service.confirm(event, signature)
        return service.propose(event, signature)


@app.post("/internal/calls/{call_id}/proposal")
def propose(request: Request, call_id: UUID, body: dict):
    return _dispatch(request, call_id, body, Proposal)


@app.post("/internal/calls/{call_id}/keypad")
def verify(request: Request, call_id: UUID, body: dict):
    return _dispatch(request, call_id, body, Keypad)


@app.post("/internal/calls/{call_id}/confirmation")
def confirm(request: Request, call_id: UUID, body: dict):
    return _dispatch(request, call_id, body, Confirmation)


@app.exception_handler(HTTPException)
@app.exception_handler(RequestValidationError)
def invalid(request, exc):
    # FastAPI defaults include the offending input, potentially even raw digits.
    try:
        call = UUID(request.path_params["call_id"])
    except (KeyError, ValueError):
        outcome = result("DENIED_INPUT")
    else:
        with psycopg.connect(app.state.database, autocommit=True) as conn:
            outcome = Control(conn, app.state.keys[0]).reject(
                call, request.url.path.split("/")[-1]
            )
    return JSONResponse(
        outcome.model_dump(), status_code=getattr(exc, "status_code", 422)
    )


@app.exception_handler(psycopg.Error)
def unavailable(request, exc):
    return JSONResponse(result("PENDING").model_dump(), status_code=503)
