from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import ValidationError

from app.contracts import result
from dialogue import budget
from dialogue.llm import Understanding
from dialogue.session import Session


class Fake:
    def __init__(self, proposal):
        self.proposal = proposal
        self.seen = []

    def propose(self, text, state):
        self.seen.append((text, state))
        if isinstance(self.proposal, Exception):
            raise self.proposal
        return self.proposal


def session(provider):
    return Session(lambda r: result("DENIED_UNVERIFIED"), provider=provider)


def test_propose_only():
    provider = Fake(Understanding(intent="balances"))
    s = session(provider)
    assert s.turn("both balances").kind == "verify"
    assert s.active.intent == "balances"
    assert provider.seen == [("both balances", {"language": "en"})]
    for raw in [
        "PIN 1212",
        "OTP 123456",
        "12345678",
        "password secret",
        "एक दो तीन चार पाँच",
    ]:
        s.turn(raw)
    assert len(provider.seen) == 1
    for bad in [
        {"intent": "ReadFullPan"},
        {"intent": "balance", "proof": True},
        {"intent": "debit_action", "action": "unblock", "polarity": "read_only"},
    ]:
        with pytest.raises(ValidationError):
            Understanding(**bad)


@pytest.mark.parametrize(
    "failure", [TimeoutError(), ConnectionError(), {"intent": "balance"}]
)
def test_fallback(failure):
    s = session(Fake(failure))
    assert s.turn("balance").kind == "verify" and s.active.intent == "balance"


def test_reserve(tmp_path, monkeypatch):
    monkeypatch.setattr(budget, "PATH", tmp_path / "ledger")
    monkeypatch.setenv("CI", "true")
    with pytest.raises(RuntimeError):
        budget.reserve("openai", "test", 1)
    for k in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(k, raising=False)

    def run(_):
        try:
            return budget.reserve("openai", "test", budget.CAP)
        except RuntimeError:
            return None

    with ThreadPoolExecutor(4) as pool:
        assert sum(bool(x) for x in pool.map(run, range(4))) == 1
    budget.settle(1, 100, 50)
    assert budget.totals()[0][3] == 300000
    budget.reserve("bedrock", "smoke", budget.CAPS["bedrock"])
    with pytest.raises(RuntimeError):
        budget.reserve("bedrock", "smoke", 0)


def test_language_preference():
    s = Session(lambda r: result("CHOOSE_ACCOUNT", labels=["1234", "0001"]), "hinglish")
    s.turn("my balance")
    assert s.turn("English nahi, Hindi mein baat karo").language == "hi"
    assert s.labels == ("1234", "0001")
    s.detected = "en"
    assert s.turn("first one").language == "hi"
    assert s.active.entities.last4 == "1234"
    s.turn("English please")
    s.detected = "hi"
    assert s.turn("हिंदी पुस्तक भंडार").language == "en"


def test_approved_rewrite(monkeypatch):
    from dialogue import answers
    from dialogue.rewrite import rewrite
    from kb.search import search

    q = "nre 24 months ₹2 lakh"
    assert rewrite(q, "fixed deposit") == q + " fixed deposit"
    assert rewrite("not an FD", "FD overdraft") == "not an FD"
    proposal = Understanding(intent="public", terms="fixed deposit")
    s = session(Fake(proposal))
    assert s.turn(q).citations[0]["id"] == "rates-3-0-6"

    def altered(q, limit):
        return [p | {"text": "unverified"} for p in search(q, limit)]

    monkeypatch.setattr(answers, "search", altered)
    assert not s.turn(q).citations
    assert not answers.answer("Royale debit lounge", "en").citations


def test_hybrid():
    from dialogue.answers import Reply
    from dialogue.wording import render

    greeting = Understanding(intent="greeting", frame="Hello. {facts}")
    assert session(Fake(greeting)).turn("Hi").text == "Hello. How can I help?"
    reply = Reply("en", "answer", "FD rate 6.35%", citations=({"id": "ref"},))
    assert render(reply, "Of course. {facts}").text == "Of course. FD rate 6.35%"
    for frame in (
        "9% {facts}",
        "Hello. {facts} approved",
        "Credit card {facts}",
        "Card blocked. {facts}",
        "ending 0123 {facts}",
        "Of course. {facts}{facts}",
    ):
        assert render(reply, frame) == reply
    for kind in ("read", "confirm", "applied", "pending", "verify"):
        private = Reply("en", kind, "Keep this intact")
        assert render(private, "Hello. {facts}") == private


@pytest.mark.parametrize("name", ["openai", "bedrock"])
def test_provider_protocol(name, monkeypatch, tmp_path):
    import json
    from types import SimpleNamespace

    from dialogue.llm import Model

    for k in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(budget, "PATH", tmp_path / "db")
    m = Model(name, "smoke")
    expected = Understanding(
        intent="debit_action", action="disable_ecom", keep="ATM", polarity="exclude"
    )

    wire = {"route": "disable_ecom", "last4": "", "keep": "ATM", "days": 0}

    def post(url, **kw):
        payload = kw["json"]
        assert (
            not payload["store"] and payload["response_format"]["json_schema"]["strict"]
        )
        content = json.dumps(wire)
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "usage": {"prompt_tokens": 20, "completion_tokens": 10},
                "choices": [{"finish_reason": "stop", "message": {"content": content}}],
            },
        )

    def converse(**kw):
        assert (
            kw["inferenceConfig"]["maxTokens"] and len(kw["toolConfig"]["tools"]) == 1
        )
        return {
            "stopReason": "tool_use",
            "usage": {"inputTokens": 20, "outputTokens": 10},
            "output": {
                "message": {
                    "content": [
                        {
                            "toolUse": {
                                "name": "proposal",
                                "input": wire,
                            }
                        }
                    ]
                }
            },
        }

    m.client = SimpleNamespace(post=post, converse=converse)
    assert m.propose("Only online off, keep ATM", {}) == expected
    assert budget.totals()[0][4:] == (20, 10)


def test_no_implied_action():
    s = session(None)
    for q in (
        "online payment on my debit card",
        "online status",
        "disable ATM and POS",
        "do not disable ECOM, keep ATM active",
        "turn off contactless and online",
    ):
        s.turn(q)
        assert not s.active or not s.active.action, q


def test_context_guards():
    s = session(Fake(Understanding(intent="handoff", handoff="Accounts")))
    assert s.turn("how much money is in my account?").kind == "verify"
    s = session(Fake(Understanding(intent="fd_rate")))
    assert s.turn("Compare savings vs fixed deposit").kind == "answer"
    assert s.turn("what would I earn on one lakh for one year?").citations
    assert not s.active
    for text in [
        "turn off online payments on my debit card",
        "online payments off, keep ATM on",
        "disable online payments, leave A.T.M. alone",
    ]:
        s = session(None)
        assert s.turn(text).kind == "verify", text
        assert s.active.action == "disable_ecom"


def test_product_first_and_hostile_rewrite():
    from app.live import spoken_turn
    from scripts.eval_v2.data import load

    provider = Fake(Understanding(intent="fd_rate"))

    def forbid(req):
        pytest.fail(f"Unexpected private route {req.intent}")

    for q in (
        "What rate for a one year FD?",
        "Royale savings minimum balance?",
        "Compare savings and FD",
    ):
        assert Session(forbid, provider=provider).turn(q).citations
    assert not provider.seen
    turns, saved, _ = load(include_blind=False)
    for row in turns:
        if row["journey"] != "info":
            continue
        texts = [row["text"]] + [
            h[row["id"]]["hypothesis"] for h in saved.values() if row["id"] in h
        ]
        for text in texts:
            s = Session(forbid, provider=provider)
            s.cascade = True
            assert s.turn(spoken_turn(text)).kind != "verify"
    assert provider.seen
    for q in (
        "What is the processing fee?",
        "How can I temporarily block my debit card?",
        "What EMI options do you offer?",
    ):
        assert Session(forbid, provider=provider).turn(q).kind != "verify"


def test_wire_contract():
    from dialogue.llm import decode, schema

    spec = schema()
    assert not spec["additionalProperties"]
    assert set(spec["properties"]) == set(spec["required"])
    base = {"route": "balance", "last4": "", "keep": "", "days": 0}
    for route in spec["properties"]["route"]["enum"]:
        assert decode(base | {"route": route})
    for invalid in (
        {"route": "debit_action"},
        {"route": "ReadFullPan"},
        {"proof": "bad"},
        {"last4": "12"},
        {"days": True},
        {"route": "disable_ecom", "keep": "ECOM"},
    ):
        with pytest.raises(ValueError):
            decode(base | invalid)
