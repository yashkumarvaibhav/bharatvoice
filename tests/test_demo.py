"""SIMULATED live demo, with two open connections to the same seed."""

from contextlib import ExitStack

import pytest

from app.live import open_call
from bank.caller import lookup_key
from control import verifier
from control.local import Stale


def test_isolated_calls(monkeypatch, simulation, db):
    dsn, entries = simulation
    monkeypatch.setenv("DATABASE_URL", dsn)
    monkeypatch.setenv("DIALOGUE", "rules")
    key = b"x" * 32
    with ExitStack() as stack:

        def start():
            (mobile,) = db.execute(
                "SELECT mobile FROM customer JOIN keypad_credential USING(cif) WHERE customer_id=%s",
                (entries[0]["customer_id"],),
            ).fetchone()
            call = open_call(key, lookup_key(mobile))
            stack.callback(call.control.conn.close)
            stack.callback(call.close)
            return call

        def state(call):
            return call.control.conn.execute(
                """SELECT block_state FROM card_controls JOIN debit_card USING(card_id)
                JOIN keypad_credential USING(cif) WHERE customer_id=%s""",
                (call.ids["customer_id"],),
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
        assert first.ids["customer_id"] == second.ids["customer_id"]
        assert first.ids["call_id"] != second.ids["call_id"]
        verify(first)
        verify(second)
        cursor = first.cursor
        with pytest.raises(Stale):
            second.step(cursor, "confirm")
        assert not verifier.authenticated(
            second.control.conn, key, *second.ids.values(), first.proof
        )
        assert first.step(cursor, "confirm")["kind"] == "applied"
        assert state(first) == "PERMANENT"
        assert state(second) == "PERMANENT"
        second.control.conn.execute("UPDATE verified_call SET expires_at=now()")
        assert second.step(second.cursor, "confirm")["kind"] != "applied"
        assert state(second) == "PERMANENT"
        first.close()
        first.control.conn.close()
        fresh = start()
        assert state(fresh) == "PERMANENT" and fresh.proof is None
        with pytest.raises(Stale):
            fresh.step(cursor, "confirm")
        verify(fresh)
        fresh.close()
        second.close()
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


@pytest.mark.parametrize("mode", ["gnani", "openai"])
def test_spend_denied_before_providers(monkeypatch, tmp_path, mode):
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
    monkeypatch.setenv("SPEECH", mode)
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


@pytest.mark.parametrize("mode", ["gnani", "openai"])
def test_hosted_gnani_launcher(mode, monkeypatch):
    from app import live, serve
    from dialogue import budget
    from voice import routing

    monkeypatch.setenv("SPEECH", mode)
    monkeypatch.setenv("BV_HOSTED", "1")
    monkeypatch.setenv("DIALOGUE", "rules")
    monkeypatch.setenv("DAILY_CENTS", "1")
    monkeypatch.setenv("TOTAL_CENTS", "1")
    monkeypatch.setattr(live, "demo", object())
    monkeypatch.setattr(serve.main, "app", serve.Starlette())
    monkeypatch.setattr(budget, "configure_demo", lambda *args: None)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("GNANI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY_DEMO", raising=False)
    with pytest.raises(RuntimeError, match="Gnani credential missing"):
        serve.application()
    monkeypatch.setenv("GNANI_API_KEY", "synthetic-only")
    with pytest.raises(RuntimeError, match="Demo credential missing"):
        serve.application()
    monkeypatch.setenv("OPENAI_API_KEY_DEMO", "synthetic-only")
    serve.application()
    asr, tts = live.providers()
    assert isinstance(asr, routing.RoutedRecogniser)
    assert isinstance(tts, routing.RoutedSynthesiser)
    assert asr.routes == tts.routes == routing.DEFAULTS
    assert serve.os.environ["DIALOGUE"] == "cascade"


def test_fallback_and_writer_share_demo_budget(monkeypatch, tmp_path):
    from dialogue import budget
    from voice import speech_usage

    for name in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(budget, "PATH", tmp_path / "demo.sqlite3")
    monkeypatch.setattr(budget, "DEMO_CAPS", None)
    monkeypatch.setattr(speech_usage, "PATH", tmp_path / "credits.sqlite3")
    budget.configure_demo(budget.PATH, 2, 2)
    budget.reserve("openai", "writer", 1_000_000)
    speech_usage.finish_tts(speech_usage.reserve("openai", "tts", 5))
    ticket = speech_usage.reserve("openai", "asr", 31 * 32000)
    with pytest.raises(budget.Limit):
        budget.reserve("openai", "writer", 1_000_000)
    with pytest.raises(budget.Limit):
        speech_usage.reserve("openai", "tts", 5)
    assert sum(row[3] for row in budget.totals()) == 19_783_334
    speech_usage.finish_asr(ticket, 3200)
    bill = speech_usage.usage()
    assert bill["nano_totals"] == {"openai": 10_028_334}
    assert [r["status"] for r in bill["calls"]] == ["settled", "settled"]
    assert sum(row[3] for row in budget.totals()) == 11_028_334
    budget.reserve("openai", "writer", 1_000_000)


@pytest.fixture
def public_app(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app import live, serve

    monkeypatch.setenv("SPEECH", "fake")
    monkeypatch.setenv("DAILY_CENTS", "0")
    monkeypatch.setenv("TOTAL_CENTS", "0")
    monkeypatch.setenv("DIALOGUE", "rules")
    monkeypatch.setenv("BV_HOSTED", "1")
    monkeypatch.setattr(serve.budget, "configure_demo", lambda *args: None)
    monkeypatch.setattr(live, "demo", object())
    monkeypatch.setattr(live, "app", FastAPI(redirect_slashes=False))
    monkeypatch.setattr(serve.main, "app", serve.Starlette())

    def client():
        return TestClient(
            serve.application(), base_url="https://bharatvoice.yashkumarvaibhav.in:8000"
        )

    return client


@pytest.mark.parametrize("key", [None, "x" * 31, "shared" * 6])
def test_no_admin_mount_with_missing_short_or_shared_key(public_app, monkeypatch, key):
    monkeypatch.setenv("DEMO_ACCESS_CODE", "shared" * 6)
    monkeypatch.delenv("BV_ADMIN_KEY", raising=False)
    if key:
        monkeypatch.setenv("BV_ADMIN_KEY", key)
    client = public_app()
    for path in ("/admin/", "/admin/customers", "/admin/records/12"):
        assert client.get(path).status_code == 404


def test_public_admin_mount(public_app, monkeypatch, simulation):
    import secrets
    from urllib.parse import urljoin

    key = secrets.token_hex(16)
    monkeypatch.setenv("BV_ADMIN_KEY", key)
    monkeypatch.setenv("DATABASE_URL", simulation[0])
    client = public_app()
    from app import admin

    origin = {"Origin": str(client.base_url).rstrip("/")}

    def login(user="admin", password=key, headers=origin):
        return client.post(
            "/admin/login", json={"user": user, "password": password}, headers=headers
        )

    def locked():
        home = client.get("/admin/")
        assert home.status_code == 200 and 'type="password"' in home.text
        assert "Customer 001" not in home.text
        for path in ("admin.js", "customers", "records/12", "records/invalid"):
            denied = client.get("/admin/" + path)
            assert denied.status_code == 401
            assert "www-authenticate" not in denied.headers
            assert denied.headers["cache-control"] == "no-store"
            assert "frame-ancestors 'none'" in denied.headers["content-security-policy"]

    locked()
    assert client.get("/admin/customers", auth=("admin", key)).status_code == 401
    assert login(headers={}).status_code == 403
    assert login(headers={"Origin": "https://example.org"}).status_code == 403
    assert client.post("/admin/login", headers=origin, content="bad").status_code == 403
    assert login(password="wrong").status_code == login(user="wrong").status_code == 401
    assert login(password={"bad": True}).status_code == 401
    locked()
    result = login()
    assert result.status_code == 204 and not result.content
    assert result.headers["cache-control"] == "no-store"
    cookie = result.headers["set-cookie"].lower()
    assert all(
        flag in cookie
        for flag in (
            "secure",
            "httponly",
            "samesite=strict",
            "path=/admin/",
            "max-age=600",
        )
    )
    assert key not in cookie
    assert "cookie" not in client.build_request("GET", "/call").headers
    assert "cookie" not in client.build_request("GET", "/administer").headers
    home = client.get("/admin/")
    assert home.status_code == 200
    assert home.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in home.headers["content-security-policy"]
    for asset in ("admin.js", "admin.css"):
        assert f'="{asset}"' in home.text
        assert client.get(urljoin(str(home.url), asset)).status_code == 200
    js = client.get("/admin/admin.js").text
    assert "fetch('customers'" in js and "fetch('records/'" in js
    assert client.get("/admin/customers").json()["customers"][11]["number"] == 12
    assert client.get("/admin/records/12").json()["number"] == 12
    assert client.get("/admin/", headers={"Host": "example.org"}).status_code == 400
    saved = client.cookies.get(admin.COOKIE)
    assert client.post("/admin/logout", json={}).status_code == 403
    assert client.post("/admin/logout", headers=origin, json={}).status_code == 204
    assert admin.COOKIE not in client.cookies
    locked()
    client.cookies.set(admin.COOKIE, saved, path="/admin/")
    locked()
    client.cookies.clear()
    assert login().status_code == 204
    now = admin.monotonic()
    monkeypatch.setattr(admin, "monotonic", lambda: now + admin.TTL + 1)
    locked()
    assert login().status_code == 204
    monkeypatch.setenv("BV_ADMIN_KEY", secrets.token_urlsafe(32))
    locked()
    monkeypatch.delenv("BV_ADMIN_KEY")
    assert client.get("/admin/").status_code == 503
