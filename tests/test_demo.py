"""SIMULATED live demo, with two open connections to the same seed."""

from contextlib import ExitStack

import pytest

from app.live import open_call
from control import verifier
from control.local import Stale


def test_isolated_calls(monkeypatch, simulation, db):
    dsn, entries = simulation
    monkeypatch.setenv("DATABASE_URL", dsn)
    monkeypatch.setenv("DIALOGUE", "rules")
    key = b"x" * 32
    with ExitStack() as stack:

        def start():
            call = open_call(key)
            stack.callback(call.control.conn.close)
            stack.callback(call.close)
            return call

        def state(call):
            return call.control.conn.execute(
                "SELECT block_state FROM card_controls"
            ).fetchone()[0]

        def verify(call):
            assert (
                call.step(call.cursor, "turn", "Permanently block my debit card")[
                    "kind"
                ]
                == "verify"
            )
            assert (
                call.step(call.cursor, "verify", entries[0]["code"].get_secret_value())[
                    "kind"
                ]
                == "confirm"
            )

        first, second = start(), start()
        assert first.ids["customer_id"] != second.ids["customer_id"]
        verify(first)
        verify(second)
        cursor = first.cursor
        with pytest.raises(Stale):
            second.step(cursor, "confirm")
        assert not verifier.authenticated(
            second.control.conn, key, *first.ids.values(), first.proof
        )
        assert first.step(cursor, "confirm")["kind"] == "applied"
        assert state(first) == "PERMANENT"
        assert state(second) == "UNBLOCKED"
        second.control.conn.execute("UPDATE verified_call SET expires_at=now()")
        assert second.step(second.cursor, "confirm")["kind"] != "applied"
        assert state(second) == "UNBLOCKED"
        first.close()
        first.control.conn.close()
        fresh = start()
        assert state(fresh) == "UNBLOCKED" and fresh.proof is None
        with pytest.raises(Stale):
            fresh.step(cursor, "confirm")
        verify(fresh)
        assert db.execute("SELECT count(*) FROM verified_call").fetchone() == (0,)


def test_shared_ledger_reopen_and_utc_rollover(monkeypatch, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from dialogue import budget

    for name in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(budget, "PATH", tmp_path / "demo.sqlite3")
    monkeypatch.setattr(budget, "DEMO_CAPS", None)
    budget.configure_demo(budget.PATH, 1, 2)

    def attempt(stage):
        try:
            return budget.reserve("openai", stage, 10_000_000)
        except budget.Limit:
            return None

    with ThreadPoolExecutor(3) as workers:
        assert list(workers.map(attempt, ("asr", "live", "tts"))).count(1) == 1
    budget.configure_demo(budget.PATH, 1, 2)
    assert attempt("tts") is None
    with pytest.raises(budget.Limit):
        budget.check_available(1)
    with budget.ledger() as db:
        db.execute("UPDATE charges SET day=date('now','-1 day')")
    assert attempt("live") == 2
    budget.settle(2, 100, 50)
    assert budget.reserve("openai", "tts", 9_700_000) == 3
    with budget.ledger() as db:
        db.execute("UPDATE charges SET day=date('now','-1 day')")
    assert attempt("asr") is None


def test_admission(monkeypatch):
    import asyncio
    import secrets
    from time import time

    from starlette.datastructures import Headers

    from app.demo import AccessDenied, Demo, Limit

    code = secrets.token_urlsafe()
    monkeypatch.setenv("DEMO_ORIGINS", "https://demo.localhost")
    monkeypatch.setenv("DEMO_ACCESS_CODE", code)
    monkeypatch.setenv("DEMO_EXPIRES_AT", "2099-01-01T00:00:00Z")
    monkeypatch.setenv("DEMO_CONCURRENCY", "1")
    demo = Demo()

    def allowed(origin, host="demo.localhost"):
        return demo.allows(Headers({"origin": origin, "host": host}))

    assert allowed("https://demo.localhost")
    assert not allowed("http://demo.localhost")
    assert not allowed("https://demo.localhost:443")
    assert not allowed("https://demo.localhost.example")
    assert not allowed("https://demo.localhost", "localhost")
    assert not demo.allows(Headers())

    class Socket:
        value = ""

        async def receive_text(self):
            return self.value

    async def run():
        socket = Socket()
        with pytest.raises(AccessDenied):
            async with demo.admit(socket):
                pytest.fail()
        socket.value = code
        async with demo.admit(socket):
            with pytest.raises(Limit):
                async with demo.admit(socket):
                    pytest.fail()
        demo.expires = time() + 0.02
        with pytest.raises(Limit):
            async with demo.admit(socket):
                await asyncio.sleep(0.1)
        assert demo.slots == 1
        with pytest.raises(Limit):
            async with demo.admit(socket):
                pytest.fail()

    asyncio.run(run())


def test_spend_denied_before_providers(monkeypatch, tmp_path):
    import asyncio
    import secrets

    from starlette.datastructures import Headers

    from app import live
    from app.demo import Demo
    from dialogue import budget
    from voice.openai_speech import headers

    code = secrets.token_urlsafe()
    monkeypatch.setenv("DEMO_ORIGINS", "https://demo.localhost")
    monkeypatch.setenv("DEMO_ACCESS_CODE", code)
    monkeypatch.setenv("DEMO_EXPIRES_AT", "2099-01-01T00:00:00Z")
    monkeypatch.setenv("SPEECH", "openai")
    monkeypatch.setenv("BV_HOSTED", "1")
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY_DEMO", raising=False)
    with pytest.raises(RuntimeError, match="credential missing"):
        headers()
    monkeypatch.setenv("OPENAI_API_KEY_DEMO", "synthetic-only")
    assert headers()["Authorization"] == "Bearer synthetic-only"
    monkeypatch.setattr(live, "demo", Demo())
    monkeypatch.setattr(budget, "PATH", tmp_path / "test.sqlite3")
    monkeypatch.setattr(budget, "DEMO_CAPS", None)
    budget.configure_demo(budget.PATH, 0, 0)
    monkeypatch.setattr(live, "open_call", lambda _: pytest.fail("opened a call"))

    class Socket:
        headers = Headers(
            {"origin": "https://demo.localhost", "host": "demo.localhost"}
        )

        async def accept(self):
            pass

        async def receive_text(self):
            return code

        async def close(self, status):
            self.status = status

    socket = Socket()
    asyncio.run(live.call_socket(socket))
    assert socket.status == 4429
    assert budget.totals() == []
