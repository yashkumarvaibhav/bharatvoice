"""D-071 SIMULATED products. No online credentials or network."""

import asyncio
import json
import time
from types import SimpleNamespace

import httpx
import pytest

from app.live import Stream
from dialogue import cache_writer as writer
from dialogue.answers import approved_passages
from dialogue.cache_checks import conflicts, difference, render_band, verify
from dialogue.generation import cache_scope, prefix, propose
from dialogue.grounding import Rejected
from dialogue.llm import Model
from voice.early import current_claim

QUESTION = "what is the personal loan tenure?"
ROW = approved_passages()["assets-p9"]
CLAIM = {
    "passage_id": ROW["id"],
    "quote": ROW["text"],
    "say": "Personal loan tenure is 12 months to 60 months.",
}
VALID = json.dumps(
    {
        "parts": [{"question": QUESTION, "status": "answered", "claims": [CLAIM]}],
        "reply": "unverified",
    }
)


def fake(monkeypatch, results):
    requests = []
    responses = iter(results)

    def handler(request):
        requests.append((request.url.host, json.loads(request.content)))
        result = next(responses)
        if isinstance(result, Exception):
            raise result
        if isinstance(result, int):
            return httpx.Response(result)

        def chunks():
            for text in (result[:20], result[20:]):
                yield (
                    "data: "
                    + json.dumps({"choices": [{"delta": {"content": text}}]})
                    + "\n\n"
                ).encode()
            yield b'data: {"choices":[{"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":65000,"completion_tokens":100}}\n\ndata: [DONE]\n'

        return httpx.Response(200, content=chunks())

    monkeypatch.setenv("META_MODEL_API_KEY", "fixture")
    monkeypatch.setattr(
        writer,
        "client_for",
        lambda *_: httpx.Client(transport=httpx.MockTransport(handler)),
    )
    monkeypatch.setattr(writer.budget, "reserve", lambda *_: 1)
    monkeypatch.setattr(writer.budget, "release", lambda *_: True)
    monkeypatch.setattr(writer.budget, "settle", lambda *_, **kw: None)
    return requests


@pytest.mark.parametrize("failure", [429, 503, httpx.ReadTimeout("timeout")])
def test_request_local_fallback(monkeypatch, failure):
    requests = fake(monkeypatch, [failure, VALID, VALID])
    model = Model("openai")
    history = []
    for _ in range(2):
        (p,) = propose(model, QUESTION, "en", history=history)
        assert p.reply.text == CLAIM["say"]
    assert [host for host, _ in requests] == [
        "api.openai.com",
        "api.meta.ai",
        "api.openai.com",
    ]
    a, b, c = [r for _, r in requests]
    assert (
        a["messages"] == b["messages"]
        and a["prompt_cache_key"] == c["prompt_cache_key"]
    )
    assert c["messages"][-2] == {"role": "assistant", "content": CLAIM["say"]}
    assert [a["model"], b["model"]] == ["gpt-6.2-sol", "muse-ember-1.1"]
    assert all(r["stream"] and r["reasoning_effort"] == "low" for _, r in requests)
    assert [s["provider"] for s in model.samples if s["status"] == "ok"] == [
        "meta",
        "openai",
    ]


@pytest.mark.parametrize(
    "invalid", ["", "{", "{}", '{"parts":[]}', VALID.replace(CLAIM["say"], "")]
)
def test_empty_retry_both_then_clarify(monkeypatch, invalid):
    requests = fake(monkeypatch, [invalid] * 4)
    (p,) = propose(Model("openai"), QUESTION, "en")
    assert [host for host, _ in requests] == ["api.openai.com", "api.meta.ai"]
    assert p.reply.text and p.reply.kind == "clarify" and not p.reply.queue


def test_empty_then_valid(monkeypatch):
    requests = fake(monkeypatch, ["", VALID])
    assert propose(Model("openai"), QUESTION, "en")[0].reply.citations
    assert [host for host, _ in requests] == ["api.openai.com", "api.meta.ai"]


def test_wall_deadline(monkeypatch):
    fake(monkeypatch, [])
    monkeypatch.setattr(writer, "LIMIT", 0.04)
    monkeypatch.setattr(writer, "read_stream", lambda *_: time.sleep(1))
    start = time.monotonic()
    (part,) = propose(Model("openai"), QUESTION, "en")
    assert time.monotonic() - start < 0.5
    assert part.reply.kind == "clarify" and not part.reply.queue


def test_limited_public_context():
    history = (
        [("old question", "discarded")]
        + [("fd tenure?", "verified")] * 7
        + [("my balance", "private")]
    )
    turns = writer.messages(
        prefix(),
        {
            "history": history,
            "caller": "my emi? what is the fd tenure?",
            "reply_language": "English",
        },
    )
    assert turns.pop(0) == {"role": "system", "content": prefix()}
    assert len(turns) == 18 and "discarded" in str(turns)
    assert all(x not in str(turns) for x in ("private", "emi"))
    assert writer.public_only("my account ending 1234") == ""
    q = "what about regular?"
    assert "senior" not in cache_scope(q, q, [{"question": q}], [("senior fd", "")])
    assert "domestic" in cache_scope(q, q, [{"question": q}], [("domestic fd", "")])


@pytest.mark.parametrize(
    "ask,opposite",
    [
        ("inward", "outward"),
        ("credit", "debit"),
        ("domestic", "NRE"),
        ("NRO", "domestic"),
        ("callable", "non-callable"),
        ("senior", "regular"),
    ],
)
def test_qualifiers(ask, opposite):
    quote = opposite + " fee ₹25"
    with pytest.raises(Rejected, match="qualifier"):
        verify(ask, {"text": quote}, quote, "Fee ₹25")


def test_competing_tariffs_and_directions():
    def row(variant, amount):
        text = f"Annual fee ₹{amount}"
        return {"section": [variant]}, text, text

    rows = [row("Gold", 200), row("Platinum", 400)]
    assert conflicts("Platinum card annual fee", rows) == {0}
    assert conflicts("card annual fee", rows) == {0, 1}
    assert not conflicts("Gold and Platinum card annual fees", rows)
    quote = "Inward = Nil | Outward = ₹20"
    with pytest.raises(Rejected):
        verify("inward charge", {"text": quote}, quote, "₹20")


def test_quote_range_and_difference():
    p = approved_passages()["rates-2-0-10"]
    assert p["text"].split("|")[0].strip() in render_band(p, p["text"], "7.10%")
    with pytest.raises(Rejected, match="range"):
        render_band(p, p["text"], "12 months to 15 months at 7.10%")
    left = ({}, "₹25", "Fee ₹25")
    right = ({}, "₹40", "Fee ₹40")
    assert "₹40 − ₹25 = ₹15" in difference(left, right, "₹15", "en")
    assert not difference(left, right, "₹14", "en")
    assert not difference(left, ({}, "₹41", "Fee ₹40"), "₹15", "en")


@pytest.mark.parametrize(
    "source,say",
    [
        ("Rs. 1,50,000", "₹१.५ लाख"),
        ("INR 1,00,00,000", "one crore"),
        ("5–7%", "५ प्रतिशत to ७ प्रतिशत"),
        ("2 to 5 lakh", "two to five lakh"),
        ("21 months", "paune do saal"),
    ],
)
def test_spoken_numbers(source, say):
    verify("", {"text": source}, source, say)
    with pytest.raises(Rejected):
        verify("", {"text": source}, source, say + " 984%")


def test_stream_before_final_without_duplicate(monkeypatch):
    fake(monkeypatch, [VALID])

    async def run():
        events = []

        class Sink:
            async def send_json(self, event):
                events.append(event["type"])

            async def send_bytes(self, data):
                events.append(data)

            def verified_audio(self, text, lang):
                return [text.encode()]

        sink = Sink()
        stream = Stream(sink, SimpleNamespace(phase="answer"), None, sink)
        async with asyncio.TaskGroup() as stream.tasks:
            stream.ack = stream.tasks.create_task(asyncio.sleep(10))
            finish = stream.claim_stream(0)
            token = current_claim.get()
            assert token
            (part,) = await asyncio.to_thread(propose, Model("openai"), QUESTION, "en")
            await asyncio.sleep(0)
            assert CLAIM["say"].encode() in events and not stream.ack
            assert finish({"text": part.reply.text, "language": "en", "kind": "answer"})
        assert events.count(CLAIM["say"].encode()) == 1 and events[-1] == "done"

    asyncio.run(run())


def test_mixed_stream_includes_requests_but_never_bank_results(caller, monkeypatch):
    from control.local import LocalCall

    requests = fake(monkeypatch, [VALID])
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        view = call.step(
            call.cursor, "turn", "what is my emi? " + QUESTION + " my fd balance?"
        )
        assert view["kind"] == "verify" and view["text"].startswith(CLAIM["say"])
        message = requests[0][1]["messages"][-1]["content"]
        assert (
            QUESTION.strip("?") in message and "emi" in message and "balance" in message
        )
        view = call.step(call.cursor, "verify", caller.entry.code)
        assert view["kind"] == "read" and view["text"].count("₹") == 2
        assert len(requests) == 1
        assert call.session.public_history[0][0] == message
        assert CLAIM["say"] in call.session.public_history[0][1]
        assert "₹" not in str(call.session.public_history)
    finally:
        call.close()


def test_stream_multiple_teams(caller, monkeypatch):
    from control.local import LocalCall

    questions = ["locker replacement fee", "credit card courier fee"]
    draft = {"parts": [{"question": q, "status": "not_in_kb"} for q in questions]}
    requests = fake(monkeypatch, [json.dumps(draft)])
    call = LocalCall(caller.control, caller.entry.customer_id, "en")
    call.session.provider = Model("openai")
    call.session.cascade = True
    try:
        view = call.step(call.cursor, "turn", "? ".join(questions) + "?")
        assert (
            view["kind"] == "clarify"
            and "Cards" in view["text"]
            and "Accounts & Deposits" in view["text"]
        )
        last = call.step(call.cursor, "turn", "Cards please")
        assert (
            last["kind"] == "acknowledged"
            and "Cards" in last["text"]
            and "delivery" in " ".join(last["summary"])
            and "delivery" not in last["text"]
            and "specialist in Cards" in last["text"]
        )
        assert len(requests) == 1
    finally:
        call.close()


def test_prose_band_and_quote_normalization():
    band = "above ₹10 lakh up to ₹25 crore"
    quote = f"Balances {band} earn 6.50%."
    assert band in render_band({}, quote, "6.50% p.a.")
    with pytest.raises(Rejected, match="range"):
        render_band({}, quote, "6.50% from ₹10 lakh to ₹25 crore")
    p = {"text": "“Entry”   Rs. 1,23,456"}
    verify("", p, '"Entry" ₹123456', "INR 123456")
    with pytest.raises(Rejected, match="span"):
        verify("", p, '"entry" ₹123456', "INR 123456")
    verify("", {"text": "₹25 lakh"}, "₹25 lakh", "twenty five lakh")
    with pytest.raises(Rejected):
        verify("", {"text": "₹5 lakh"}, "₹5 lakh", "twenty five lakh")


def test_clipping_cannot_remove_a_qualifier_or_threshold():
    body = "Non-callable deposits pay 6%."
    with pytest.raises(Rejected, match="qualifier"):
        verify("callable deposits", {"text": body}, "callable deposits pay 6%.", "6%")
    body = "For balances above ₹10 lakh up to ₹25 crore the rate is 6.50%."
    with pytest.raises(Rejected, match="range"):
        render_band({"text": body}, "6.50%", "6.50%")


def test_writer_delta_cannot_publish_prices():
    from dialogue.generation import screen

    row = approved_passages()["rates-2-0-10"]
    q = "compare regular and senior fd rates"
    claims = [
        {"passage_id": row["id"], "quote": row["text"], "say": s}
        for s in ("Regular 7.10%.", "Senior 7.60%. The difference is 9%.")
    ]
    claims[1]["difference"] = "9%"
    part = {"question": q, "status": "answered", "type": "public", "claims": claims}
    diagnostic = {"rejections": []}
    results = screen([part], q, "en", [], diagnostic)
    assert not results
    assert diagnostic["rejections"] == ["table_only", "table_only"]
    # Arithmetic is now performed on selected rows. No streamed writer
    # percentage may slip through even with a correct proposed difference.
    claims[1].update(say="Senior 7.60%.", difference="0.50%")
    assert not screen([part], q, "en", [], diagnostic)
