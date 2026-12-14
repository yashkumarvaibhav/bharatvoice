import asyncio
import json
from pathlib import Path
from uuid import uuid4

import httpx

from app.console import app
from control.policy import Control
from control.queue import Handoff
from dialogue.answers import Reply
from scripts.queue_demo import export, replay


def test_sample_and_reporting(db, simulation, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", simulation[0])
    start = db.execute("SELECT coalesce(max(event_id),0) FROM audit_event").fetchone()[
        0
    ]
    call = replay(db, simulation[1][0])
    sample = export(db, call)
    expected = json.loads(Path("docs/reports/05-d6.json").read_text())
    for trace in (sample, expected):
        for event in trace["events"]:
            assert event.pop("at").endswith("+00:00")
    assert sample == expected
    assert db.execute(
        """SELECT count(*),sum(clarifications),count(*) FILTER (WHERE high_friction),
      count(*) FILTER (WHERE unresolved) FROM journey JOIN transfer USING(call_id) WHERE offer_id>%s""",
        (start,),
    ).fetchone() == (7, 1, 3, 7)
    assert db.execute(
        """SELECT count(*) FROM journey_report WHERE median_audio_ms IS NOT NULL"""
    ).fetchone() == (0,)
    secret = simulation[1][0]["code"].get_secret_value()

    async def exercise():
        opts = {
            "transport": httpx.ASGITransport(app=app),
            "base_url": "http://localhost",
        }
        async with httpx.AsyncClient(**opts) as a, httpx.AsyncClient(**opts) as b:
            response = await a.get("/queue")
            assert (
                response.status_code == 200
                and "no-store" in response.headers["cache-control"]
            )
            for value in (
                str(call),
                secret,
                str(simulation[1][0]["customer_id"]),
                "last4",
                "signature",
                "customer_id",
                "call_id",
                "request_id",
            ):
                assert value not in response.text
            data = response.json()
            calls = data["calls"]
            assert calls[0]["reason"] == "Unrecognised card payment"
            assert calls[0]["events"][0]["language"] == "hinglish"
            assert not any(e["event"] == "bank_call" for e in calls[0]["events"])
            assert (
                sum(row["calls"] for row in data["report"])
                == db.execute("SELECT count(*) FROM journey").fetchone()[0]
            )
            path = "/queue/" + calls[0]["ticket"]
            header = {"X-Console": "1"}
            assert (await a.post(path + "/claim")).status_code == 403
            assert (await a.post(path + "/claim", headers=header)).status_code == 200
            assert (await a.get("/queue")).json()["calls"][0][
                "assignment"
            ] == "Assigned to you"
            assert (await b.get("/queue")).json()["calls"][0][
                "assignment"
            ] == "Assigned to another agent"
            for action in ("claim", "release"):
                assert (
                    await b.post(path + "/" + action, headers=header)
                ).status_code == 409
            assert (await a.post(path + "/release", headers=header)).status_code == 200
            pending = next(c for c in calls if not c["received"])
            assert (
                await b.post("/queue/" + pending["ticket"] + "/claim", headers=header)
            ).status_code == 409

    asyncio.run(exercise())


def test_resolved_and_switched(db):
    call = uuid4()
    observer = Handoff(Control(db, bytes(32)), call)
    observer.observe(Reply("hi", "clarify", ""))
    observer.observe(Reply("en", "answer", ""))
    assert db.execute(
        "SELECT language,clarifications,unresolved,high_friction FROM journey WHERE call_id=%s",
        (call,),
    ).fetchone() == ("en", 1, False, False)
