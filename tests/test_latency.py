"""Offline regressions for the SIMULATED fast path."""

import asyncio
from threading import Event
from types import SimpleNamespace

from app.contracts import result
from app.live import Stream
from dialogue import llm
from dialogue.session import Session
from voice.playback import sentences
from voice.providers import Transcript


def test_protected_turn_skips_planner(monkeypatch):
    calls = []
    released = Event()
    model = llm.Model("openai", "live")

    def slow(*args):
        calls.append("model")
        released.wait(2)
        return llm.Understanding(intent="balance")

    monkeypatch.setattr(model, "request", slow)
    monkeypatch.setattr(llm, "LIVE_SECONDS", 0.05)
    s = Session(
        lambda req: calls.append(req.intent) or result("DENIED_UNVERIFIED"),
        provider=model,
    )
    s.cascade = True
    try:
        assert s.turn("temporarily block my debit card").kind == "verify"
        assert calls == ["debit_action"]
        s.clear()
        assert s.turn("both balances separately").kind == "clarify"
    finally:
        released.set()
        model.close()
    assert calls == ["debit_action"] and not s.active


def test_ordered_overlap_and_cancel():
    async def run():
        started = asyncio.Event()
        stopped = asyncio.Event()

        class Voice:
            async def speak(self, text, lang):
                if text == "Rate 1.25.":
                    yield b"a"
                    await asyncio.wait_for(started.wait(), 1)
                    yield b"b"
                else:
                    assert text == "Next. Last."
                    started.set()
                    try:
                        for _ in range(12):
                            yield b"c"
                    finally:
                        stopped.set()

        stream = sentences(Voice(), "Rate 1.25. Next. Last.", "en")
        assert b"".join([x async for x in stream]) == b"ab" + b"c" * 12
        started.clear()
        stopped.clear()
        stream = sentences(Voice(), "Rate 1.25. Next. Last.", "en")
        assert await anext(stream) == b"a"
        await started.wait()
        await stream.aclose()
        await asyncio.wait_for(stopped.wait(), 1)

    asyncio.run(run())


def test_pause_replays_entire_prefix_without_submitting_clipped_turn():
    heard = []
    actions = []
    outputs = []

    class Phone:
        phase = "ready"
        cursor = "test"
        session = SimpleNamespace(language="en")

        async def listen(self, chunks):
            heard.append([c async for c in chunks])
            yield Transcript("balance", "en", True)

        async def speak(self, *args):
            yield bytes(3200)

        async def send_bytes(self, b):
            pass

        async def send_json(self, m):
            outputs.append(m["type"])

        def step(self, *args):
            actions.append(args[1])
            self.phase = "verify"
            return {"text": "Verify", "language": "en"}

    async def run():
        phone = Phone()
        stream = Stream(phone, phone, phone, phone)
        loud = b"\xff\x1f" * 1600
        quiet = bytes(3200)
        prefix = [loud] * 12 + [quiet] * 7
        async with asyncio.TaskGroup() as stream.tasks:
            for frame in prefix:
                await stream.frame(frame)
            await asyncio.sleep(0.01)
            assert len(heard[0]) == 15 and not actions
            for frame in [loud] + [quiet] * 9:
                await stream.frame(frame)
            await stream.input
            assert stream.paused
            await stream.frame(loud)
            assert not stream.frames
        assert heard[1] == prefix + [loud] + [quiet] * 9
        assert actions == ["turn"] and "ack" not in outputs

    asyncio.run(run())


def test_scoped_retraction_vs_ambiguous_pair():
    from dialogue.session import corrected_ending

    s = Session(lambda req: result("DENIED_UNVERIFIED"))
    ambiguous = "temporarily block debit card ending 1234 or ending 4321"
    assert not s.fast_request(ambiguous)
    assert not corrected_ending(ambiguous)
    fixed = "temporarily block debit card ending 1234, sorry, ending 4321"
    assert s.fast_request(fixed).entities.last4 == "4321"
    assert not s.fast_request(fixed + " and ending 9999")


def test_cloud_default_is_cascade(simulation, monkeypatch):
    from app.live import open_call

    monkeypatch.setenv("DATABASE_URL", simulation[0])
    monkeypatch.setenv("SPEECH", "openai")
    monkeypatch.delenv("DIALOGUE", raising=False)
    call = open_call(bytes(32))
    try:
        assert call.session.cascade and call.session.provider.name == "openai"
        assert call.session.provider.client is None
        call.session.provider.close()
    finally:
        call.close()
        call.control.conn.close()


def test_ack_requires_slow_current_work(monkeypatch):
    from time import monotonic

    from app.live import app

    sent = []

    class Phone:
        phase = "ready"
        session = SimpleNamespace(language="en")

        async def send_bytes(self, data):
            sent.append(data)

        async def send_json(self, event):
            sent.append(event["type"])

    async def run():
        p = Phone()
        stream = Stream(p, p, p, p)
        stream.last_voice = monotonic() - 2
        stream.busy = True
        from voice.waiting import select

        monkeypatch.setattr(
            app.state,
            "ack",
            {("en", select("en", "product", None)): b"ack"},
            raising=False,
        )
        await stream.acknowledge(-1)
        assert not sent
        await stream.acknowledge(0)
        assert sent == ["ack", b"ack"]
        stream.busy = False
        await stream.acknowledge(0)
        assert len(sent) == 2

    asyncio.run(run())


def test_bounded_read_scope():
    from dialogue.session import explicit_read

    s = Session(lambda req: result("DENIED_UNVERIFIED"))
    assert s.fast_request("both account balances separately").intent == "balances"
    assert s.fast_request("outstanding amount on my loan").intent == "loan_outstanding"
    for q in (
        "both loan and account balances",
        "is my loan outstanding or closed?",
        "both credit card balances",
        "don't check my loan outstanding",
    ):
        assert explicit_read(q) is None


def test_realtime_reuses_completed_stream_only(monkeypatch):
    import json

    from dialogue import budget
    from voice.openai_speech import Realtime

    turns = []
    opened = []

    class WS:
        close_code = None

        async def send(self, raw):
            if json.loads(raw)["type"] == "input_audio_buffer.commit":
                self.committed.set()

        async def __aiter__(self):
            await self.committed.wait()
            self.committed.clear()
            yield json.dumps(
                {"type": "input_audio_buffer.committed", "item_id": str(len(turns))}
            )
            yield json.dumps(
                {
                    "type": "conversation.item.input_audio_transcription.completed",
                    "item_id": str(len(turns)),
                    "transcript": "balance",
                }
            )

    async def open_fake(self, stack):
        ws = WS()
        ws.committed = asyncio.Event()
        opened.append(ws)
        stack.callback(setattr, ws, "close_code", 1000)
        return ws

    async def frames():
        yield bytes(3200)

    async def run():
        instance = Realtime(capped=True)
        await instance.warm()
        for _ in range(2):
            assert [r.text async for r in instance.listen(frames())] == ["balance"]
        await instance.close()
        assert len(opened) == 1 and opened[0].close_code == 1000
        assert len(turns) == 2 and all(x["limit"] == 20 for x in turns)

    monkeypatch.setattr(Realtime, "open", open_fake)
    monkeypatch.setattr(budget, "reserve", lambda *args, **kwargs: turns.append(kwargs))
    asyncio.run(run())


def test_missing_card_slots_skip_model_and_control():
    class Counter:
        def __init__(self):
            self.calls = 0

        def propose(self, *args):
            self.calls += 1
            raise TimeoutError

    model = Counter()
    requests = []
    s = Session(requests.append, provider=model)
    s.cascade = True
    assert s.turn("I lost my card. Please block it.").kind == "clarify"
    assert s.asking == "kind"
    assert s.turn("Debit card.").kind == "clarify"
    assert s.asking == "duration"
    assert not requests and model.calls == 0


def test_only_static_switch_question_can_be_warmed():
    from dialogue.actions import describe, switch_question

    for lang in ("en", "hi", "hinglish"):
        for verb in ("enable", "disable"):
            for channel in ("pos", "ecom", "atm"):
                action = verb + "_" + channel
                prompt = switch_question(lang, action)
                assert not any(c.isdigit() for c in prompt)
                for label in ("0001", "0002"):
                    reply = describe(lang, action, label)
                    assert reply.text.startswith(prompt + " ") and label in reply.text
                    assert not describe(
                        lang, action, label, applied=True
                    ).text.startswith(prompt)


def test_tail_starts_while_first_sentence_waits():
    async def run():
        started = asyncio.Event()

        class Voice:
            async def speak(self, text, language):
                if text == "First.":
                    await asyncio.wait_for(started.wait(), 1)
                    yield b"a"
                else:
                    started.set()
                    yield b"b"

        assert [p async for p in sentences(Voice(), "First. Next.", "en")] == [
            b"a",
            b"b",
        ]

    asyncio.run(run())


def test_currency_and_labels_are_spoken_differently():
    from voice.offline import spoken_numbers

    assert (
        spoken_numbers("Account ending 0123 has ₹5200.", "en")
        == "Account ending 0 1 2 3 has 5200 rupees."
    )
    assert spoken_numbers("खाते 0123 में ₹5200 हैं।", "hi") == "खाते 0 1 2 3 में 5200 रुपये हैं।"


def test_early_commit_preserves_pause_and_final_only():
    from scripts.benchmark.pauses import probe

    async def run():
        rows = await asyncio.gather(probe(8, 5), probe(8, 10), probe(8, 12, "and"))
        assert all(not row["false_cut"] and row["commits"] == 2 for row in rows)

    asyncio.run(run())


def test_hesitation_delays_commit_and_resumption_backs_off():
    from scripts.benchmark.pauses import LOUD, SILENCE

    class Phone:
        early_commit = True
        phase = "ready"
        session = SimpleNamespace(language="en")

        async def send_json(self, event):
            pass

        async def listen(self, frames):
            async for _ in frames:
                pass
            yield Transcript("test", "en", True)

    async def run():
        p = Phone()
        stream = Stream(p, p, p, p)
        async with asyncio.TaskGroup() as stream.tasks:
            for frame in [LOUD] * 5 + [SILENCE] + [LOUD] * 5 + [SILENCE] * 3:
                await stream.frame(frame)
            assert stream.frames is not None
            await stream.frame(SILENCE)
            assert stream.guard
            for frame in [LOUD] * 8 + [SILENCE] * 5:
                await stream.frame(frame)
            assert stream.frames is not None
            await stream.frame(SILENCE)
            assert stream.guard
            await stream.event({"action": "mute"})
            assert stream.ack is None

    asyncio.run(run())


def test_standby_belongs_to_one_call_and_never_sends_speculative_audio(monkeypatch):
    from dialogue import budget
    from voice.openai_speech import Realtime

    opened = []
    charges = []

    async def open_fake(self, stack):
        opened.append(self)
        stack.callback(opened.remove, self)
        return SimpleNamespace(close_code=None)

    async def run():
        one, two = Realtime(capped=True), Realtime(capped=True)
        await one.warm_standby()
        await one.warm_standby()
        assert one.ready and not two.ready
        assert opened == [one.standby] and not charges
        seen = []

        async def listen(chunks):
            seen.append(chunks)
            yield Transcript("complete", "en", True)

        monkeypatch.setattr(one.standby, "listen", listen)
        assert [t.text async for t in one.listen("frames")] == ["complete"]
        assert seen == ["frames"] and not charges
        await one.close()
        assert not opened and not one.ready

    monkeypatch.setattr(Realtime, "open", open_fake)
    monkeypatch.setattr(budget, "reserve", lambda *a, **kw: charges.append(1))
    asyncio.run(run())
