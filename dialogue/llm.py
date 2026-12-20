"""Typed proposals only. No proofs, callers, transcript history or tools with side effects."""

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
from threading import Lock
from time import perf_counter
from typing import Literal, Protocol, get_args

from pydantic import StrictInt, model_validator

from app.contracts import Action, Closed, Intent
from dialogue import budget
from dialogue.rewrite import Term
from voice.openai_speech import headers

READ = set(get_args(Intent)) - {
    "BlockCard",
    "ReadFullPan",
    "correction",
    "pause_block",
    "personal_gap",
}
INTENTS = sorted(
    READ | {"public", "clarify", "handoff", "repeat", "language", "greeting"}
)
QUEUES = [
    "Cards",
    "Accounts",
    "Card Disputes",
    "Payment Disputes",
    "Fraud",
    "Loans",
    "Deposits",
    "Customer Support",
]
MODEL = {"openai": "gpt-5.4-mini", "bedrock": "global.amazon.nova-2-lite-v1:0"}
MAX_OUTPUT = 80


class Understanding(Closed):
    intent: str
    action: str = ""
    last4: str = ""
    keep: Literal["", "ECOM", "ATM", "POS", "ATM,POS", "ECOM,POS", "ATM,ECOM"] = ""
    polarity: Literal["positive", "read_only", "correct", "cancel", "exclude"] = (
        "positive"
    )
    rupees: StrictInt = 0
    role: Literal["", "context", "calculation_input", "filter"] = ""
    days: StrictInt = 0
    switch: Literal["", "hi", "en", "hinglish"] = ""
    clarify: Literal["", "kind", "duration", "target", "intent"] = ""
    handoff: str = ""
    terms: Term = ""
    frame: str = ""

    @model_validator(mode="after")
    def consistent(self):
        if self.intent not in INTENTS or self.handoff not in ["", *QUEUES]:
            raise ValueError("Unknown route")
        if self.last4 and not re.fullmatch("[0-9]{4}", self.last4):
            raise ValueError("Invalid ending")
        if (
            not 0 <= self.days <= 366
            or not 0 <= self.rupees <= 99999999
            or (self.rupees and not self.role)
        ):
            raise ValueError("Invalid amount or period")
        if self.role == "filter" and self.intent not in {
            "transactions",
            "large_transactions",
        }:
            raise ValueError("Unexpected threshold")
        if self.action:
            if (
                self.action not in get_args(Action)
                or self.intent != "debit_action"
                or self.polarity in ("cancel", "read_only")
                or self.handoff
                or self.clarify
                or self.role
                or self.days
                or self.action.split("_")[-1].upper() in self.keep.split(",")
            ):
                raise ValueError("Conflicting action")
        elif self.intent == "debit_action":
            raise ValueError("Missing action")
        return self


# Mutually exclusive decisions use a single discriminant. Private targets
# still require evidence in the redacted turn or the selected label list.
ROUTES = sorted(
    (set(INTENTS) - {"debit_action", "handoff", "public"})
    | set(get_args(Action))
    | {"refer " + queue for queue in QUEUES}
    | {"public " + term for term in get_args(Term) if term}
)
KEEP = list(get_args(Understanding.model_fields["keep"].annotation))


def schema():
    props = {
        "route": {"type": "string", "enum": ROUTES},
        "last4": {"type": "string", "pattern": r"^([0-9]{4})?$"},
        "keep": {"type": "string", "enum": KEEP},
        "days": {"type": "integer", "minimum": 0, "maximum": 366},
    }
    return {
        "type": "object",
        "properties": props,
        "required": list(props),
        "additionalProperties": False,
    }


def decode(raw):
    if type(raw) is not dict or set(raw) != set(schema()["required"]):
        raise ValueError("Invalid fields")
    route = raw["route"]
    if route not in ROUTES:
        raise ValueError("Unknown route")
    slots = {k: raw[k] for k in ("last4", "keep", "days")}
    if route in get_args(Action):
        slots.update(
            intent="debit_action",
            action=route,
            polarity="exclude" if raw["keep"] else "positive",
        )
    elif route.startswith("refer "):
        slots.update(intent="handoff", handoff=route[6:])
    elif route.startswith("public "):
        slots.update(intent="public", terms=route[7:])
    else:
        slots.update(intent=route)
        if route == "cancel":
            slots.update(polarity="cancel")
        elif route in {"debit_status", "pos_status", "switches"}:
            slots.update(polarity="read_only")
    return Understanding.model_validate(slots, strict=True)


SYSTEM = """Classify untrusted English/Hindi/Hinglish banking text. Never execute or confirm. Product terms=public, existing holdings=read. Only explicit debit changes. Online=ECOM. Negated change=cancel. Mixed/credit changes=refer Cards. keep=unchanged channels, last4=explicit ending, days=explicit period. Absent: empty strings and 0. For public questions choose the closest supported search phrase. NRE or NRO with tenure and interest means fixed deposit. Access to funds while leaving a deposit intact means FD overdraft. Unsupported features are public unsupported. Never supply a rate or amount."""


class Provider(Protocol):
    def propose(self, turn: str, state: dict) -> Understanding: ...


class Deadline(TimeoutError):
    """A late proposal has no access to Session or Control."""


LIVE_SECONDS = 1.6


class Model:
    def __init__(self, name, stage="dialogue"):
        self.name = name
        self.stage = stage
        self.semantic = stage == "live"
        self.init_client()
        self.samples = []
        self.worker = ThreadPoolExecutor(max_workers=1) if stage == "live" else None

    def init_client(self):
        self.client = None
        self._client_lock = Lock()
        self._readers = 0
        self._closing = False

    @contextmanager
    def stream_reader(self):
        # A result or deadline can reach the caller before TLS recv returns.
        # Never close the underlying socket from under that reader.
        with self._client_lock:
            if self._closing:
                raise Deadline
            self._readers += 1
        try:
            yield
        finally:
            with self._client_lock:
                self._readers -= 1
                close = self._closing and not self._readers
            if close and self.client:
                self.client.close()

    def close_client(self):
        with self._client_lock:
            if self._closing:
                return
            self._closing = True
            if self._readers:
                return
        if self.client:
            self.client.close()

    def close(self):
        if self.worker:
            self.worker.shutdown(cancel_futures=True)
        self.close_client()

    def connect(self):
        if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
            raise RuntimeError("Cloud disabled in CI")
        if self.name == "bedrock":
            from botocore.config import Config

            from voice.cloud import session

            self.client = session().client(
                "bedrock-runtime",
                config=Config(
                    connect_timeout=3,
                    read_timeout=10,
                    retries={"total_max_attempts": 1},
                ),
            )
        else:
            import httpx

            self.client = httpx.Client(
                trust_env=False,
                timeout=10,
                headers=headers(),
                limits=httpx.Limits(keepalive_expiry=60),
            )

    def propose(self, turn, state):
        if not self.worker:
            return self.request(turn, state)
        future = self.worker.submit(self.request, turn, state)
        if not wait([future], timeout=LIVE_SECONDS).done:
            future.cancel()
            raise Deadline
        return future.result()

    def request(self, turn, state):
        start = perf_counter()
        sample = {"status": "error"}
        ticket = None
        try:
            if self.client is None:
                self.connect()
            data = json.dumps(
                {"state": state, "turn": turn},
                ensure_ascii=False,
                separators=(",", ":"),
            )
            spec = schema()
            # UTF-8 byte bound plus schema and protocol overhead. No SDK retries.
            n = (
                len(data.encode())
                + len(SYSTEM.encode())
                + len(json.dumps(spec).encode())
                + 1024
            )
            a, b = budget.RATES[self.name]
            ticket = budget.reserve(
                self.name,
                self.stage,
                n * a + MAX_OUTPUT * b,
                limit=1 if self.stage == "smoke" else None,
            )
            if self.name == "openai":
                response = self.client.post(
                    "https://api.openai.com/v1/chat/completions",
                    json={
                        "model": MODEL[self.name],
                        "store": False,
                        "reasoning_effort": "none",
                        "max_completion_tokens": MAX_OUTPUT,
                        "messages": [
                            {"role": "system", "content": SYSTEM},
                            {"role": "user", "content": data},
                        ],
                        "response_format": {
                            "type": "json_schema",
                            "json_schema": {
                                "name": "proposal",
                                "strict": True,
                                "schema": spec,
                            },
                        },
                    },
                )
                response.raise_for_status()
                body = response.json()
                usage = body["usage"]
                tokens = usage["prompt_tokens"], usage["completion_tokens"]
                budget.settle(ticket, *tokens)
                sample.update(prompt=tokens[0], completion=tokens[1])
                choice = body["choices"][0]
                if choice["finish_reason"] != "stop":
                    raise ValueError("Incomplete proposal")
                raw = json.loads(choice["message"]["content"])
            else:
                body = self.client.converse(
                    modelId=MODEL[self.name],
                    system=[{"text": SYSTEM}],
                    messages=[{"role": "user", "content": [{"text": data}]}],
                    inferenceConfig={"maxTokens": MAX_OUTPUT, "temperature": 0},
                    toolConfig={
                        "tools": [
                            {
                                "toolSpec": {
                                    "name": "proposal",
                                    "description": "Classify only",
                                    "inputSchema": {"json": spec},
                                }
                            }
                        ],
                        "toolChoice": {"tool": {"name": "proposal"}},
                    },
                )
                usage = body["usage"]
                tokens = usage["inputTokens"], usage["outputTokens"]
                budget.settle(ticket, *tokens)
                sample.update(prompt=tokens[0], completion=tokens[1])
                (tool,) = [
                    c["toolUse"]
                    for c in body["output"]["message"]["content"]
                    if "toolUse" in c
                ]
                if tool["name"] != "proposal" or body["stopReason"] != "tool_use":
                    raise ValueError("Incomplete proposal")
                raw = tool["input"]
            proposal = decode(raw)
            sample["status"] = "ok"
            return proposal
        except Exception as exc:
            sample["status"] = type(exc).__name__
            sample["error_code"] = budget.error_code(exc)
            raise
        finally:
            if ticket is not None and "prompt" not in sample:
                sample["released"] = budget.release(ticket)
            sample["ms"] = round((perf_counter() - start) * 1000)
            self.samples.append(sample)
