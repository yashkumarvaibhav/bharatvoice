"""12d. Only synthetic fixtures and real, disposable PostgreSQL schemas."""

import json
import secrets
from collections import Counter
from contextlib import contextmanager
from uuid import UUID, uuid4

import openpyxl
import pytest
from fastapi.testclient import TestClient

from app import admin, live
from app.contracts import Keypad, Proposal
from bank.caller import lookup_key, match
from bank.seed import BOOK, seed
from control import verifier
from scripts.callers import mobile_for

PUBLIC = "How is a fixed deposit different from a savings account?"
BALANCE = "What is my savings account balance?"


@pytest.fixture
def phone(monkeypatch, simulation):
    monkeypatch.setenv("DATABASE_URL", simulation[0])
    monkeypatch.setenv("DIALOGUE", "rules")
    key = secrets.token_bytes(32)

    @contextmanager
    def connect(mobile):
        call = live.open_call(key, lookup_key(mobile))
        try:
            yield call
        finally:
            call.close()
            call.control.conn.close()

    return connect


def turn(call, text):
    return call.step(call.cursor, "turn", text)


def verify(call, entry):
    return call.step(call.cursor, "verify", entry["code"])


def test_every_caller_and_original_flags(phone, db, simulation, caplog):
    entries = simulation[1]
    assert len({entry["code"].get_secret_value() for entry in entries}) == 100
    book = openpyxl.load_workbook(BOOK, read_only=True, data_only=True)
    rows = list(book["Customer_Master"].values)[1:]
    shapes = Counter()
    cards = 0
    for entry, row in zip(entries, rows, strict=True):
        mobile = str(row[1])
        labels = [row[i][-4:] for i in (3, 6, 9) if row[i]]
        shapes[len(labels)] += 1
        state = db.execute(
            """SELECT last4,block_state,ecom,pos,atm FROM debit_card JOIN card_controls
               USING(card_id) WHERE cif=%s""",
            (row[2],),
        ).fetchone()
        if row[20]:
            cards += 1
            assert state == (
                row[20],
                "UNBLOCKED",
                *(x == "Enabled" for x in row[21:24]),
            )
        else:
            assert state is None
        with phone(mobile) as call:
            assert call.ids["customer_id"] == UUID(entry["customer_id"])
            public = turn(call, PUBLIC)
            assert public["kind"] == "answer" and public["sources"] and not call.proof
            prompt = turn(call, BALANCE)
            assert prompt["kind"] == "verify" and "₹" not in prompt["text"]
            response = verify(call, entry)
            assert call.proof
            if len(labels) > 1:
                assert response["kind"] == "clarify"
                assert call.session.labels == tuple(labels)
                assert all(x in response["text"] for x in labels)
                words = [
                    "zero",
                    "one",
                    "two",
                    "three",
                    "four",
                    "five",
                    "six",
                    "seven",
                    "eight",
                    "nine",
                ]
                choice = " ".join(words[int(n)] for n in labels[-1])
                response = call.speech(call.cursor, choice)
            assert response["kind"] == "read" and labels[-1] in response["text"]
            assert "₹" in response["text"]
            sinks = str(
                (public, prompt, response, call.session.public_history, call.ids)
            )
            if mobile in sinks or entry["code"].get_secret_value() in sinks:
                pytest.fail("Private input reached a call sink")
    assert cards == 79 and shapes == {1: 42, 2: 39, 3: 19}
    assert not db.execute("SELECT 1 FROM verified_call").fetchone()
    events = str(
        db.execute("SELECT event,detail,reason,last4 FROM audit_event").fetchall()
    )
    for entry, row in zip(entries, rows, strict=True):
        if any(
            s in caplog.text + events
            for s in (str(row[1]), entry["code"].get_secret_value())
        ):
            pytest.fail("Private input in events or logs")


def test_upgrade_existing(db, simulation, tmp_path):
    path = tmp_path / ".demo-codes.json"
    old = simulation[1][:5]
    verifier.save_demo([dict(e, code=e["code"].get_secret_value()) for e in old], path)
    with db.transaction(force_rollback=True):
        db.execute("ALTER TABLE keypad_credential DROP COLUMN issued")
        db.execute("ALTER TABLE card_write DROP COLUMN durable")
        db.execute("ALTER TABLE card_controls DROP COLUMN revision")
        db.execute("ALTER TABLE pending_action DROP COLUMN revision")
        db.execute("UPDATE keypad_credential SET failures=2")
        before = dict(db.execute("SELECT customer_id,digest FROM keypad_credential"))
        with pytest.raises(ValueError):
            seed(db, previous=tmp_path / "missing")
        upgraded = seed(db, previous=path)
        assert len({r["code"] for r in upgraded}) == 100
        assert db.execute(
            "SELECT bool_and(failures=2) FROM keypad_credential"
        ).fetchone()[0]
        for previous, current in zip(old, upgraded[:5], strict=True):
            assert previous["customer_id"] == current["customer_id"]
            if previous["code"].get_secret_value() != current["code"]:
                pytest.fail("Issued credential changed")
        assert (
            sum(
                before[c] == d
                for c, d in db.execute(
                    "SELECT customer_id,digest FROM keypad_credential"
                )
            )
            == 5
        )
        verifier.save_demo(upgraded, path)
        assert path.stat().st_mode & 0o777 == 0o600
        assert seed(db, previous=path) == []
        for entry in json.loads(path.read_text()):
            status, _ = verifier.verify(
                db,
                bytes(32),
                uuid4(),
                entry["customer_id"],
                Keypad(call_id=uuid4(), **entry).code,
            )
            assert status == "VERIFIED"


@pytest.mark.parametrize(
    "raw", [None, 123, "", "0" * 9, "0" * 11, "٠" * 10, "0" * 9 + "\n", " " + "0" * 9]
)
def test_invalid(raw):
    with pytest.raises(ValueError):
        lookup_key(raw)


def test_guests_and_ambiguous(phone, db, simulation):
    mobile = mobile_for(db, simulation[1][0])
    second = mobile_for(db, simulation[1][1])
    try:
        db.execute("UPDATE customer SET mobile=%s WHERE mobile=%s", (mobile, second))
        for candidate in ("0" * 10, mobile):
            with phone(candidate) as call:
                assert call.ids["customer_id"] is None
                assert turn(call, PUBLIC)["sources"]
                for query in [BALANCE, "Temporarily block my debit card"]:
                    view = turn(call, query)
                    assert view["kind"] == "handoff" and view["team"]
                    assert not view["protected_speech"] and "₹" not in view["text"]
                assert call.step(call.cursor, "accept")["kind"] == "acknowledged"
                assert not db.execute(
                    "SELECT 1 FROM audit_event WHERE call_id=%s AND event='bank_call'",
                    (call.ids["call_id"],),
                ).fetchone()
                assert not call.proof
    finally:
        db.execute(
            "UPDATE customer SET mobile=%s FROM keypad_credential k WHERE k.cif=customer.cif AND customer_id=%s",
            (second, simulation[1][1]["customer_id"]),
        )


def test_scoped_choice_and_follow_up(phone, db, simulation):
    entry = simulation[1][0]
    with phone(mobile_for(db, entry)) as call:
        assert call.offered_choice("zero zero zero two") is None
        assert call.choice_input("0002") == "[redacted]"
        assert turn(call, BALANCE)["kind"] == "verify"
        assert verify(call, entry)["kind"] == "clarify"
        for invalid in (
            "PIN 0002",
            "0002 5",
            "one two three four",
            "1234",
            "OTP ending 0002",
            "0002 or 0001",
        ):
            assert call.offered_choice(invalid) is None
        assert call.choice_input("ending 9999") == "[redacted]"
        assert call.choice_input("0002") == "second"
        assert "0002" in call.speech(call.cursor, "० ० ० २")["text"]
        assert call.plan.account_label == "0002"
        assert call.offered_choice("0002") is None
        assert turn(call, "What is the latest debit on that account?")["kind"] == "read"
        assert call.session.active.entities.last4 == "0002"
        assert call.proof


def test_concurrent_owners(phone, db, simulation):
    a, b = simulation[1][:2]
    with phone(mobile_for(db, a)) as first, phone(mobile_for(db, b)) as second:
        for call in (first, second):
            assert turn(call, BALANCE)["kind"] == "verify"
        assert verify(first, b)["kind"] == "verify"
        verify(second, b)
        verify(first, a)
        assert first.proof and second.proof
        assert (
            first.control.propose(
                Proposal(**first.ids, intent="balance"), second.proof
            ).code
            == "DENIED_UNVERIFIED"
        )
        assert match(db, lookup_key(mobile_for(db, b))) == second.ids["customer_id"]


@pytest.fixture
def records(monkeypatch, phone):
    key = secrets.token_urlsafe(32)
    monkeypatch.setenv("BV_ADMIN_KEY", key)
    with TestClient(admin.app, base_url="http://localhost") as client:
        client.auth = ("admin", key)
        yield client


def test_admin_is_separate_and_read_only(records, db, monkeypatch):
    with TestClient(admin.app, base_url="http://localhost") as anonymous:
        for path in ("/", "/admin.css", "/admin.js", "/records/1"):
            assert anonymous.get(path).status_code == 401
            assert (
                anonymous.get(path, auth=("admin", secrets.token_hex(32))).status_code
                == 401
            )
    assert records.post("/records/1").status_code == 405
    assert records.get("/records/101").status_code == 404
    assert records.get("/records/1").headers["cache-control"] == "no-store"
    assert records.get("/records/1").json()["total"] == 100
    db.execute("""INSERT INTO card_write(request_id,card_id,action,before_state,after_state)
          SELECT gen_random_uuid(),card_id,'temporary_block','{}','{}'
          FROM debit_card ORDER BY cif LIMIT 1""")
    data = records.get("/records/1").json()
    assert not data["changes"] and len(data["legacy"]) == 1
    assert data["cards"][0]["block_state"] == "UNBLOCKED"
    assert all(
        k not in str(data)
        for k in ("mobile", "customer_id", "cif", "digest", "request_id", "card_id")
    )
    monkeypatch.delenv("BV_ADMIN_KEY")
    assert records.get("/records/1").status_code == 503


def test_no_card(phone, db, simulation, records):
    number = db.execute("""SELECT n FROM (SELECT row_number() OVER (ORDER BY cif) n,cif FROM customer)
      c LEFT JOIN debit_card USING(cif) WHERE card_id IS NULL LIMIT 1""").fetchone()[0]
    entry = simulation[1][number - 1]
    assert records.get(f"/records/{number}").json()["cards"] == []
    with phone(mobile_for(db, entry)) as call:
        assert turn(call, "Temporarily block debit card")["kind"] == "verify"
        assert verify(call, entry)["kind"] == "handoff"
        assert not call.binding


def test_durable_changes(phone, db, simulation, records):
    entry = simulation[1][0]
    mobile = mobile_for(db, entry)
    for index, (question, field, value) in enumerate(
        [
            ("Temporarily block my debit card", "block_state", "TEMPORARY"),
            ("Unblock my debit card", "block_state", "UNBLOCKED"),
            ("Enable online payments on my debit card", "ecom", True),
            ("Disable POS on my debit card", "pos", False),
            ("Enable ATM on my debit card", "atm", True),
            ("Permanently block my debit card", "block_state", "PERMANENT"),
        ],
        1,
    ):
        before = records.get("/records/1").json()["cards"][0][field]
        with phone(mobile) as call:
            assert turn(call, question)["kind"] == "verify"
            assert verify(call, entry)["kind"] == "confirm"
            assert records.get("/records/1").json()["cards"][0][field] == before
            assert call.step(call.cursor, "confirm")["kind"] == "applied"
        assert db.execute(
            f"""SELECT {field} FROM card_controls JOIN debit_card USING(card_id)
           JOIN keypad_credential USING(cif) WHERE customer_id=%s""",
            (entry["customer_id"],),
        ).fetchone() == (value,)
        snapshot = records.get("/records/1").json()
        assert snapshot["cards"][0][field] == value
        assert len(snapshot["changes"]) == index
        receipt = snapshot["changes"][0]
        assert (receipt["before"], receipt["after"]) == (before, value)
        assert db.execute(
            "SELECT to_char(recorded_at AT TIME ZONE 'Asia/Kolkata','YYYY-MM-DD\"T\"HH24:MI:SS') FROM card_write ORDER BY recorded_at DESC LIMIT 1"
        ).fetchone() == (receipt["at"],)
        with phone(mobile) as fresh:
            assert turn(fresh, BALANCE)["kind"] == "verify"
            verify(fresh, entry)
            intent = "debit_status" if field == "block_state" else "switches"
            assert (
                fresh.control.propose(
                    Proposal(**fresh.ids, intent=intent), fresh.proof
                ).fields[field]
                == value
            )
    assert seed(db) == []
    after = records.get("/records/1").json()
    assert after == snapshot | {"checked": after["checked"]}


def test_stale_revision_and_failed_commit(db, verified, simulation):
    event = verified.prepare()
    other = Keypad(call_id=uuid4(), **simulation[1][0])
    signature = verified.control.keypad(other).fields["signature"]
    ids = other.model_dump(exclude={"code"})
    replacement = verified.control.propose(
        Proposal(**ids, intent="debit_action", action="enable_ecom"), signature
    )
    concurrent = event.model_copy(
        update={
            **ids,
            "action": "enable_ecom",
            "request_id": replacement.fields["request_id"],
        }
    )
    assert verified.control.confirm(concurrent, signature).code == "APPLIED"
    assert verified.confirm(event).code == "DENIED_CONFIRMATION"
    event = verified.prepare()
    db.execute("""CREATE FUNCTION fail_commit() RETURNS trigger LANGUAGE plpgsql AS $$
       BEGIN RAISE EXCEPTION 'SIMULATED commit failure'; END $$;
       CREATE CONSTRAINT TRIGGER reject_receipt AFTER INSERT ON card_write
       DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION fail_commit()""")
    try:
        assert verified.confirm(event).code == "FAILED"
    finally:
        db.execute(
            "DROP TRIGGER reject_receipt ON card_write; DROP FUNCTION fail_commit()"
        )
    assert verified.confirm(event).code == "DENIED_CONFIRMATION"
    assert not db.execute(
        "SELECT 1 FROM card_write WHERE request_id=%s", (event.request_id,)
    ).fetchone()
    assert verified.propose("debit_status").fields["block_state"] == "UNBLOCKED"


def test_socket_admission_is_neutral_and_one_shot(
    phone, db, simulation, monkeypatch, caplog
):
    from starlette.websockets import WebSocketDisconnect

    from voice.fake import Rehearsal

    seen = []
    calls = []
    original = live.identify

    def observe(conn, key):
        calls.append(True)
        return original(conn, key)

    class Tone(Rehearsal):
        async def speak(self, text, language):
            seen.append((text, language))
            yield bytes(3200)

    monkeypatch.setattr(live, "providers", lambda: (Tone(), Tone()))
    monkeypatch.setattr(live, "identify", observe)
    mobile = mobile_for(db, simulation[1][0])
    headers = {"origin": "http://localhost", "host": "localhost"}
    with TestClient(live.app, base_url="http://localhost") as client:
        for path in ("/records/1", "/admin", "/admin.js", "/web/admin.js"):
            assert client.get(path).status_code == 404
        with client.websocket_connect("/call", headers=headers) as ws:
            ws.send_text("x" * 10)
            with pytest.raises(WebSocketDisconnect):
                ws.receive_json()
        assert not calls
        for n, (candidate, lang) in enumerate(
            ((mobile, "hi"), ("0" * 10, "en"), (mobile, "hinglish")), 1
        ):
            with client.websocket_connect("/call", headers=headers) as ws:
                ws.send_text(candidate)
                assert ws.receive_json() == {"type": "admitted"}
                ws.send_json({"action": "greet", "value": lang})
                while True:
                    msg = ws.receive()
                    if msg.get("text") and json.loads(msg["text"])["type"] == "done":
                        break
                assert (
                    " ".join(t.strip() for t, k in seen if k == lang)
                    == live.WELCOME[lang]
                )
                ws.send_text("0" * 10)
                with pytest.raises(WebSocketDisconnect):
                    ws.receive_json()
            assert len(calls) == n
    if mobile in caplog.text + str(seen):
        pytest.fail("Caller input leaked")


def test_guest_mixed_public_and_personal(phone, monkeypatch, simulation):
    from kb import compact
    from tests.test_binding import raw
    from tests.test_cache_stream import fake

    with phone("0" * 10) as call:
        monkeypatch.setattr(
            compact,
            "retrieve_compact",
            lambda *_args, **_kwargs: compact.pack([["assets-p9"]]),
        )
        call.session.provider = live.product_writer(simulation[0])
        call.session.cascade = True
        public = "What is the domestic FD minimum?"
        personal = "Check my savings balance"
        fake(
            monkeypatch,
            [
                raw(
                    {
                        "type": "personal",
                        "question": personal,
                        "intent": "account.balance",
                    },
                    {
                        "type": "public",
                        "question": public,
                        "query": {
                            "family": "deposit",
                            "fact": "minimum",
                            "operation": "new",
                            "shared": {"residency": ["domestic", public]},
                        },
                    },
                )
            ],
        )
        view = turn(call, personal + "? " + public)
        call.session.provider.close()
        assert view["sources"] and "1,000" in view["text"], view["text"]
        assert view["team"] and view["kind"] == "handoff"
        assert not call.proof and not view["protected_speech"]


def test_invalid_receipt_rolls_back(db, verified, monkeypatch):
    from bank import writes

    event = verified.prepare()
    original = writes.apply

    def damaged(conn, event, **kwargs):
        response = original(conn, event, **kwargs)
        conn.execute("DELETE FROM card_write WHERE request_id=%s", (event.request_id,))
        return response

    monkeypatch.setattr(writes, "apply", damaged)
    assert verified.confirm(event).code == "FAILED"
    assert verified.confirm(event).code == "DENIED_CONFIRMATION"
    assert verified.propose("debit_status").fields["block_state"] == "UNBLOCKED"


def test_expired_menu_and_third_account(phone, db, simulation):
    n = db.execute("""SELECT n FROM (SELECT row_number() OVER (ORDER BY cif) n,cif FROM customer)
        c JOIN savings USING(cif) WHERE slot=3 LIMIT 1""").fetchone()[0]
    entry = simulation[1][n - 1]
    for expired in (True, False):
        with phone(mobile_for(db, entry)) as call:
            assert turn(call, BALANCE)["kind"] == "verify"
            assert verify(call, entry)["kind"] == "clarify"
            labels = call.session.labels
            assert len(labels) == 3
            if expired:
                db.execute(
                    "UPDATE verified_call SET expires_at=now() WHERE call_id=%s",
                    (call.ids["call_id"],),
                )
            result = call.speech(call.cursor, "third")
            if expired:
                assert not call.proof and not result["protected_speech"]
                assert "₹" not in result["text"] and not call.session.labels
            else:
                assert result["kind"] == "read" and labels[2] in result["text"]
