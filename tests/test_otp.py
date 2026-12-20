"""SIMULATED verification. No issued code in assertion output or saved fixtures."""

import asyncio
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.console import timeline
from app.contracts import Keypad
from app.live import Stream
from control import verifier
from control.local import LocalCall, Stale
from scripts.callers import mobile_for

REQUEST = "temporarily block my debit card"


@pytest.fixture
def phone(caller):
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    try:
        yield call
    finally:
        call.close()


def start(call):
    view = call.step(call.cursor, "turn", REQUEST)
    assert view["kind"] == "verify"
    return call.issue_otp(view["cursor"])["code"]


def wrong(code):
    return ("0" if code[0] != "0" else "1") + code[1:]


@pytest.mark.parametrize("bad", ["1" * n for n in (5, 7, 9)] + ["١" * 6, "x" * 6])
def test_keypad_shape(caller, bad):
    with pytest.raises(ValidationError):
        Keypad(**caller.ids, code=bad)


def test_binding_reissue_and_expiry(phone, caller, simulation, monkeypatch):
    now = 100
    monkeypatch.setattr(verifier, "monotonic", lambda: now)
    draws = iter([42, 913])
    monkeypatch.setattr(verifier.secrets, "randbelow", lambda _: next(draws))
    first = start(phone)
    if len(first) != 6 or not first.startswith("0"):
        pytest.fail("Leading zero lost")
    otp = phone.otp
    salt = otp.salt
    call, customer = phone.ids["call_id"], caller.entry.customer_id
    assert not otp.matches(uuid4(), customer, first)
    assert not otp.matches(call, simulation[1][1]["customer_id"], first)
    assert otp.matches(call, customer, first)
    second = caller.control.issue_otp(call, customer, otp)["code"]
    assert otp.salt != salt and not otp.matches(call, customer, first)
    now += 299.99
    assert otp.matches(call, customer, second)
    now += 0.01
    assert phone.step(phone.cursor, "verify", second)["kind"] == "verify"
    assert not phone.proof and not otp.active() and otp.digest is None


@pytest.mark.parametrize("operator", [False, True])
def test_success_consumes_both_paths(phone, caller, operator):
    code = start(phone)
    cursor = phone.cursor
    result = phone.step(cursor, "verify", caller.entry.code if operator else code)
    assert result["kind"] == "confirm" and phone.proof
    assert not phone.otp.active()
    with pytest.raises(Stale):
        phone.step(cursor, "verify", code)
    replay = caller.control.keypad(Keypad(**phone.ids, code=code), otp=phone.otp)
    assert replay.code == "VERIFICATION_FAILED"


def test_shared_lockout_and_retry(phone, caller, db):
    code = start(phone)
    for bad in (wrong(code), wrong(caller.entry.code.get_secret_value())):
        assert phone.step(phone.cursor, "verify", bad)["kind"] == "verify"
        assert phone.issue_otp(phone.cursor) is None
    assert phone.step(phone.cursor, "verify", wrong(code))["kind"] == "handoff"
    assert not phone.proof and not phone.otp.active()
    assert caller.control.keypad(caller.entry).code == "LOCKED"
    assert (
        caller.control.keypad(Keypad(**phone.ids, code=code), otp=phone.otp).code
        == "LOCKED"
    )
    assert (
        caller.control.issue_otp(uuid4(), caller.entry.customer_id, phone.otp) is None
    )
    assert db.execute("SELECT count(*) FROM verified_call").fetchone() == (0,)


@pytest.mark.parametrize("finish", ["cancel", "close"])
def test_teardown_and_stale_delivery(phone, finish):
    assert phone.issue_otp(phone.cursor) is None
    start(phone)
    cursor = phone.cursor
    if finish == "cancel":
        phone.step(cursor, "cancel")
    else:
        phone.close()
    assert not phone.otp.active() and phone.issue_otp(cursor) is None


@pytest.mark.parametrize("customer", [None, uuid4()])
def test_no_delivery_for_unknown(caller, customer, db):
    call = LocalCall(caller.control, customer, "en")
    try:
        view = call.step(call.cursor, "turn", REQUEST)
        if customer is None:
            assert view["kind"] != "verify"
        assert call.issue_otp(call.cursor) is None
        assert not any(
            e["event"] == "otp_issued" for e in timeline(db, call.ids["call_id"])
        )
    finally:
        call.close()


@pytest.mark.parametrize("streamed", [False, True])
def test_socket_only_once_and_no_leaks(phone, db, simulation, caplog, capsys, streamed):
    public, speech, sms = [], [], []

    class Sink:
        async def send_json(self, event):
            if event["type"] == "simulated_otp":
                assert set(event) == {"type", "mobile_last4", "code"}
                assert public[-1]["view"]["kind"] == "verify"
                assert event["mobile_last4"] == mobile_for(db, simulation[1][0])[-4:]
                sms.append(event["code"])
            else:
                public.append(event)

        async def speak(self, text, language):
            speech.append(text)
            yield bytes(3200)

        async def send_bytes(self, data):
            pass

    async def run():
        sink = Sink()
        stream = Stream(sink, phone, sink, sink)
        view = phone.step(phone.cursor, "turn", REQUEST)
        async with asyncio.TaskGroup() as stream.tasks:
            if streamed:
                queue = asyncio.Queue()
                queue.put_nowait((view, None))
                await stream.play_claims(queue, stream.generation)
            else:
                await stream.reply(view)
                await stream.output
            assert len(sms) == 1
            await stream.event(
                {"action": "verify", "cursor": phone.cursor, "value": wrong(sms[0])}
            )
            await stream.output
            assert len(sms) == 1 and phone.phase == "verify"
            assert phone.step(phone.cursor, "verify", sms[0])["kind"] == "confirm"
            assert phone.proof

    asyncio.run(run())
    events = db.execute(
        "SELECT event,detail,reason,last4,request_id FROM audit_event WHERE call_id=%s",
        (phone.ids["call_id"],),
    ).fetchall()
    assert [row for row in events if row[0] == "otp_issued"] == [
        ("otp_issued", None, None, None, None)
    ]
    sinks = (
        public,
        speech,
        events,
        phone.session.public_history,
        caplog.text,
        capsys.readouterr(),
    )
    if sms[0] in str(sinks):
        pytest.fail("SIMULATED verification leaked outside its dedicated frame")
