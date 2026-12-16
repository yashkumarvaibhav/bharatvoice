"""One public JSON stream with a shared wall deadline and isolated credentials."""

import json
import logging
import os
import re
from contextlib import nullcontext
from queue import Empty, Queue
from threading import Event, Thread
from time import monotonic

import httpx

from dialogue import budget, prompt_cache
from dialogue.grounding import Rejected
from kb.retrieve import UNSAFE

LIMIT = 8.0
PROVIDERS = (
    ("openai", "gpt-6.2-sol", "https://api.openai.com/v1", 2000, 100, 10000),
    ("meta", "muse-ember-1.1", "https://api.meta.ai/v1", 70, 2, 350),
)
LUNA = ("openai", "gpt-6-luna", PROVIDERS[0][2], 100, 10, 500)
WRITERS = {
    "luna-low": (LUNA, "low"),
    "luna-default": (LUNA, None),
    "ember": (PROVIDERS[1], "low"),
    "sol": (PROVIDERS[0], "low"),
}
IDENTIFIER = re.compile(
    r"\b(?:ending|last four|ends in|account number|card number|my name|registered address|mailing address|email|customer id|ifsc|aadhaar|pan number|i owe|my balance is)\b|आखिरी|अंतिम अंक|\d(?:[ -]*\d){7,}|\[redacted\]",
    re.IGNORECASE,
)


CLAUSES = re.compile(r"[?।;]|,(?!\d)|\b(?:and|aur|then|also)\b|और")


def public_only(q, *, planning=False):
    from dialogue.holdings import intent
    from dialogue.questions import ACTION, URGENT
    from dialogue.rewrite import existing_read, private_query, product_terms
    from dialogue.session import redact

    q = q.casefold()
    safe = redact(q)
    if (
        not safe
        or UNSAFE.search(q)
        or IDENTIFIER.search(
            re.sub(
                r"(?:last four|आखिरी चार)(?!\s*\d)|(?<=what )i owe\b|\bemail(?= (?:delivery|service|charges?|fees?))",
                "",
                q,
            )
            if planning
            else q
        )
        or re.search(
            r"(?<![₹\d])\b\d{4}\b(?!\s*(?:rupees?|inr|rs|रुपये))",
            re.sub(r"₹\s+", "₹", safe),
        )
    ):
        return ""
    if planning:
        # Never reintroduce the original digit sequence after normalization.
        q = safe
        # Allow requests for fields, never volunteered private values.
        if re.search(
            r"(?:my|mera|meri|mere|मेर[ीेा]).{0,32}(?:balance|emi|outstanding|limit|बैलेंस|किस्त)\s*(?:is|hai|है|of|=|:)?\s*(?:₹|\d|one |two |three |four |five |six |seven |eight |nine |एक |दो )",
            q,
        ):
            return ""
        return q
    clauses = CLAUSES.split(q)
    keep = [
        s.strip()
        for s in clauses
        if s.strip()
        and not (
            intent(s)
            or (existing_read(s) or private_query(s))
            and not product_terms(s)
            or ACTION.search(s)
            or URGENT.search(s)
        )
    ]
    return q if len(keep) == sum(bool(s.strip()) for s in clauses) else "? ".join(keep)


def messages(instruction, data):
    from dialogue.planner import FOLLOWUPS

    planning = data.get("planning", False)
    caller = public_only(data["caller"], planning=planning)
    if not caller:
        raise Rejected("private")
    if "compact" in data:
        from dialogue.probe import COMPACT_SYSTEM

        if instruction != COMPACT_SYSTEM:
            raise Rejected("compact instruction")
        result = [
            {"role": "system", "content": instruction},
            {"role": "system", "content": data["compact"]},
        ]
    else:
        result = prompt_cache.leading_messages(instruction)
    result.append(
        {
            "role": "system",
            "content": "Reply language: "
            + data["reply_language"]
            + ". Omit effective dates unless asked."
            + (FOLLOWUPS if planning and "compact" not in data else "")
            + (
                " Continue the previous public exchange. Resolve references using history, or ask one clarifying question."
                if data.get("followup")
                else ""
            )
            + (
                " Ordered alternatives and confirmed conditions: "
                + json.dumps(data["request"], ensure_ascii=False)
                if data.get("request") and "compact" in data
                else ""
            )
            + (
                " Latest explicit conditions: " + json.dumps(data["conditions"])
                if data.get("conditions")
                else ""
            ),
        }
    )
    if "query_state" in data:
        from dialogue.queries import without_cells

        for message in result[:-1]:
            message["content"] = without_cells(message["content"])
        result[-1]["content"] += " Public query state: " + json.dumps(
            data["query_state"], ensure_ascii=False
        )
    for question, reply in data.get("history", ()):
        if (
            question
            and question == public_only(question, planning=planning)
            and not UNSAFE.search(reply)
        ):
            result.extend(
                [
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": reply},
                ]
            )
    result.append(
        {
            "role": "user",
            "content": caller,
        }
    )
    if data.get("correction"):
        result.append({"role": "system", "content": data["correction"]})
    return result


def client_for(model, provider):
    if provider == "openai":
        if model.client is None:
            if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
                raise Rejected("offline")
            if getattr(model, "evaluation_headers", None):
                model.client = httpx.Client(
                    trust_env=False, headers=model.evaluation_headers()
                )
            elif getattr(model, "knowledge_mode", None) == "compact":
                model.connect()
            elif os.getenv("BV_HOSTED") != "1" and os.getenv("OPENAI_API_KEY"):
                model.client = httpx.Client(
                    trust_env=False,
                    headers={"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"]},
                )
            else:
                model.connect()
        return nullcontext(model.client)
    if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        raise Rejected("offline")
    return httpx.Client(
        trust_env=False,
        headers={"Authorization": "Bearer " + os.environ["META_MODEL_API_KEY"]},
    )


def read_stream(model, provider, url, request, deadline, events, cancelled):
    try:
        with (
            client_for(model, provider) as client,
            client.stream(
                "POST",
                url + "/chat/completions",
                json=request,
                timeout=max(0.01, deadline - monotonic()),
            ) as response,
        ):
            if response.is_error:
                response.read()
            response.raise_for_status()
            for line in response.iter_lines():
                if cancelled.is_set():
                    return
                if line.startswith("data:"):
                    raw = line[5:].strip()
                    if raw == "[DONE]":
                        break
                    events.put(json.loads(raw))
        events.put(None)
    except BaseException as exc:  # noqa: BLE001 - deliver cancellation to reservation owner
        events.put(exc)


def receive(model, provider, url, request, deadline, progress):
    # HTTP read timeouts alone do not stop a slow trickle of SSE frames.
    events = Queue()
    cancelled = Event()
    Thread(
        target=read_stream,
        args=(model, provider, url, request, deadline, events, cancelled),
        daemon=True,
    ).start()
    content = ""
    finish = usage = None
    model.reported_model = None
    try:
        while True:
            left = deadline - monotonic()
            if left <= 0:
                raise TimeoutError
            event = events.get(timeout=left)
            if event is None:
                break
            if isinstance(event, BaseException):
                raise event
            if "error" in event:
                failure = Rejected("provider")
                failure.provider_error = event["error"]
                raise failure
            if re.fullmatch(r"[a-zA-Z0-9_.:/-]{1,100}", str(event.get("model") or "")):
                model.reported_model = event["model"]
            usage = event.get("usage") or usage
            if event.get("choices"):
                choice = event["choices"][0]
                finish = choice.get("finish_reason") or finish
                delta = choice["delta"].get("content") or ""
                content += delta
                if progress and ("]" in delta or "}" in delta):
                    progress(content)
            if usage and finish:
                break
    except Empty:
        raise TimeoutError from None
    finally:
        cancelled.set()
    if not content.strip():
        return "", usage
    if finish != "stop":
        return "", usage
    return content, usage


def parse(content, *, caller=None):
    draft = json.loads(content)
    # A single public lookup can omit the redundant question envelope. Do
    # not infer personal intents, actions or positions in a mixed response.
    if caller and isinstance(draft, dict):
        if set(draft) == {"query"}:
            draft = {"parts": [draft]}
        parts = draft.get("parts")
        if isinstance(parts, list) and len(parts) == 1 and isinstance(parts[0], dict):
            part = parts[0]
            if "query" in part and part.get("type", "public") in ("public", "query"):
                part["type"] = "public"
                part.setdefault("question", caller)
    if not 1 <= len(draft["parts"]) <= 12:
        raise Rejected("parts")
    if any(
        isinstance(p, dict) and ("answer" in p or "topic" in p) for p in draft["parts"]
    ):
        from dialogue.plan_schema import Plan

        Plan.model_validate(draft)
    for p in draft["parts"]:
        if not isinstance(p, dict):
            raise Rejected("part")
        strict = "answer" in p
        if strict:
            from dialogue.plan_schema import normalize

            clean = normalize(p)
            p.clear()
            p.update(clean)
        kind = p.get("type", "public")
        p.setdefault("status", kind if kind in ("not_in_kb", "clarify") else "answered")
        if kind == "clarify":
            p["type"] = "public"
        if not isinstance(p.get("question"), str) or p["status"] not in (
            "answered",
            "not_in_kb",
            "clarify",
        ):
            raise Rejected("part")
        kind = p.get("type", "public")
        if kind not in {"public", "personal", "action", "not_in_kb"}:
            raise Rejected("type")
        p["type"] = "not_in_kb" if p["status"] == "not_in_kb" else kind
        if kind in {"personal", "action"}:
            p["type"] = kind
            p["claims"] = []
            continue
        # Normalize lossless public-only shorthand before schema validation.
        if (
            kind == "public"
            and "claims" not in p
            and {"passage_id", "quote", "say"} <= p.keys()
        ):
            p["claims"] = [{k: p[k] for k in ("passage_id", "quote", "say")}]
        if isinstance(p.get("claims"), list):
            p["claims"] = [
                {"row_id": c}
                if isinstance(c, str) and re.fullmatch(r"[a-z][a-z0-9-]+:\d+", c)
                else c
                for c in p["claims"]
            ]
        # Ignore arbitrary extra fields such as private routing or a slot prompt.
        for key in set(p) - {
            "type",
            "question",
            "query",
            "claims",
            "clarify",
            "status",
            "attribute",
            "operation",
            "follow_up",
            "options",
            "team",
            "topic",
            "scope",
        }:
            del p[key]
        if strict:
            p["_strict"] = True
        p.setdefault("claims", [])
        if (
            not p["question"].strip()
            or not isinstance(p["claims"], list)
            or not isinstance(p.get("clarify", ""), str)
        ):
            raise Rejected("part")
        if (
            p["status"] == "answered"
            and "query" not in p
            and not any(
                c.get("row_id") or isinstance(c.get("say"), str) and c["say"].strip()
                for c in p["claims"]
            )
        ):
            raise Rejected("empty")
        for c in p["claims"]:
            if c.get("row_id"):
                if not isinstance(c["row_id"], str):
                    raise Rejected("row")
                continue
            if not all(isinstance(c[k], str) for k in ("passage_id", "quote", "say")):
                raise Rejected("claim")
    return draft


def answer(model, instruction, data, cap):
    if model.name != "openai":
        raise Rejected("provider")
    preset = getattr(model, "comparison_writer", None)
    live = "compact" in data and not preset
    if live:
        reasoning = "low"
        routes = [LUNA, WRITERS["ember"][0]]
        if data.get("recovery"):
            routes = [LUNA]
    elif preset:
        writer, reasoning = WRITERS[preset]
        routes = [writer, writer]
    else:
        routes, reasoning = PROVIDERS, "low"
    limit = getattr(model, "writer_deadline", LIMIT) if preset else LIMIT
    deadline = monotonic() + (min(3.0, limit) if data.get("correction") else limit)
    deadline = min(deadline, data.get("deadline", deadline))
    turns = messages(instruction, data)
    publication = instruction if "compact" in data else None
    retry = False
    rejected_query = None
    original_plan = None
    fallback_reason = None
    for attempt, (provider, name, url, a, cached_rate, b) in enumerate(routes, 1):
        if preset and attempt > 1 and not retry:
            break
        start = monotonic()
        if getattr(data.get("progress"), "published", False):
            raise Rejected("published")
        if live and attempt > 1 and deadline - start < 1.0:
            break
        if data.get("correction_started"):
            break
        if (
            start >= deadline
            or provider == "meta"
            and not os.getenv("META_MODEL_API_KEY")
        ):
            continue
        sample = {
            "stage": "writer",
            "attempt": attempt,
            "fallback_reason": fallback_reason,
            "recovery": bool(data.get("recovery")),
            "reasoning": reasoning or "default",
            "model": name,
            "provider": provider,
            "status": "error",
        }
        request = {
            "messages": turns,
            "model": name,
            **({"reasoning_effort": reasoning} if reasoning else {}),
            "stream": True,
            "stream_options": {"include_usage": True},
            "response_format": {"type": "json_object"},
        }
        if "query_state" in data:
            from dialogue.plan_schema import response_format

            request["response_format"] = response_format()
        if provider == "openai":
            request.update(
                store=False,
                **prompt_cache.openai_options(publication),
                max_completion_tokens=cap,
            )
        else:
            request.update(max_tokens=cap)
        # Published OpenAI token count plus instruction/framing headroom.
        bound = (
            (
                84000
                if provider == "openai" and "compact" not in data
                else len(turns[0]["content"].encode())
            )
            + len(json.dumps(turns[1:], ensure_ascii=False).encode())
            + len(json.dumps(request["response_format"]).encode())
            + 1024
        )
        cold = (
            a * 5 // 4 if (live or preset) and provider == "openai" else a
        ) * bound + b * cap
        try:
            ticket = budget.reserve(provider, "writer-" + name, cold)
        except RuntimeError:
            if preset:
                model.samples.append(sample | {"status": "budget", "ms": 0})
                raise Rejected("budget") from None
            if provider == "openai" and os.getenv("META_MODEL_API_KEY"):
                fallback_reason = "budget"
                model.samples.append(sample | {"status": "budget", "ms": 0})
                continue
            if budget.DEMO_CAPS is not None:
                raise
            raise Rejected("budget") from None
        if data.get("correction"):
            data["correction_started"] = True
        try:
            # A comparison never reuses uncertain spend, even on cancellation.
            if preset or live:
                sample["unreceipted_bound"] = cold
            attempt_deadline = deadline
            if (
                live
                and attempt == 1
                and len(routes) > 1
                and os.getenv("META_MODEL_API_KEY")
                and deadline - start > 3
            ):
                attempt_deadline -= min(2.8, (deadline - start) * 0.35)
            with (
                nullcontext()
                if preset or live
                else budget.provider_attempt(ticket, sample)
            ):
                content, usage = receive(
                    model,
                    provider,
                    url,
                    request,
                    attempt_deadline,
                    data.get("progress"),
                )
                sample["reported_model"] = getattr(model, "reported_model", None)
                if tape := getattr(model, "tape", None):
                    tape.capture(content)
                if usage:
                    n, m = usage["prompt_tokens"], usage["completion_tokens"]
                    details = usage.get("prompt_tokens_details") or {}
                    cached = details.get("cached_tokens", 0)
                    written = details.get(
                        "cache_write_tokens", details.get("cache_creation_tokens")
                    )
                    # Hold the maximum write premium when a comparison
                    # receipt does not distinguish written and ordinary input.
                    premium = (live or preset) and provider == "openai"
                    unknown = (n - cached) if premium and written is None else 0
                    cost = budget.settle(
                        ticket,
                        n,
                        m,
                        rates=(a, b),
                        cached=cached,
                        cache_rate=cached_rate,
                        written=(written or unknown) if premium else 0,
                    )
                    sample.pop("unreceipted_bound", None)
                    sample.update(
                        prompt=n,
                        completion=m,
                        cached=cached,
                        written=written,
                        nanodollars=(cost - unknown * a // 4)
                        if cost is not None
                        else None,
                        write_uncertainty=unknown * a // 4,
                        reasoning_tokens=(
                            usage.get("completion_tokens_details") or {}
                        ).get("reasoning_tokens"),
                    )
                    if provider == "openai":
                        prompt_cache.window.record(sample, n, cached)
                elif not content and not preset and not live:
                    raise Rejected("empty")
            from dialogue.queries import Conflict, Invalid
            from dialogue.repair import Violation, check_agenda, detail, preserves

            draft = None
            try:
                draft = parse(
                    content, caller=data["caller"] if "query_state" in data else None
                )
                if validate := data.get("validate_queries"):
                    if original_plan and not preserves(original_plan, draft):
                        raise Violation(
                            "changed", "Repair changed the original request."
                        )
                    validate(draft["parts"], data["caller"])
                    if any(
                        p.get("_strict")
                        or p.get("topic")
                        or p.get("type") == "personal"
                        for p in draft["parts"]
                    ):
                        check_agenda(draft["parts"], data["caller"])
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                if (
                    "query_state" in data
                    and content.strip()
                    and not isinstance(exc, json.JSONDecodeError)
                ):
                    sample["query_error"] = getattr(exc, "key", "schema")
                    hint = detail(exc)
                    if attempt == 1:
                        turns = [
                            *turns,
                            {
                                "role": "system",
                                "content": hint
                                + " Repair once. Preserve other parts and caller conditions. Never change terms to obtain a price.",
                            },
                        ]
                    if draft and not original_plan:
                        if isinstance(exc, (Violation, Conflict)) and getattr(
                            exc, "key", ""
                        ) not in ("quote", "row", "changed", "coverage"):
                            original_plan = draft
                        if (
                            isinstance(exc, Invalid)
                            and (len(draft["parts"]) == 1 or original_plan)
                            and all(
                                not p.get("claims") or p.get("_strict")
                                for p in draft["parts"]
                            )
                            and exc.key not in ("row", "quote", "changed", "coverage")
                        ):
                            rejected_query = draft
                if not usage and not preset and not live:
                    sample["released"] = budget.release(ticket)
                retry = True
                fallback_reason = (
                    "invalid_query" if sample.get("query_error") else "invalid_response"
                )
                if (
                    live
                    and attempt == 1
                    and len(routes) > 1
                    and not os.getenv("META_MODEL_API_KEY")
                ):
                    routes[1] = LUNA
                sample["status"] = "invalid" if content.strip() else "empty"
                if getattr(data.get("progress"), "published", False):
                    raise Rejected("published") from None
                continue
            sample["blank_reply"] = (
                "reply" in draft and not str(draft.get("reply") or "").strip()
            )
            sample["reply_omitted"] = "reply" not in draft
            sample["status"] = "ok"
            return draft
        except budget.Limit:
            raise
        except Exception as exc:  # noqa: BLE001 - never retain provider payloads
            sample["error_code"] = budget.error_code(exc)
            sample["status"] = getattr(
                getattr(exc, "response", None), "status_code", type(exc).__name__
            )
            fallback_reason = (
                "timeout"
                if isinstance(exc, (TimeoutError, httpx.TimeoutException))
                else "provider_unavailable"
            )
            if (
                live
                and isinstance(exc, httpx.HTTPStatusError)
                and exc.response.status_code in {400, 401, 403, 404, 429}
            ):
                sample["released"] = budget.release(ticket)
                sample.pop("unreceipted_bound", None)
            if getattr(data.get("progress"), "published", False):
                raise Rejected("unavailable") from None
            continue
        finally:
            if sample.get("released") and sample.get("status") in {
                "TimeoutError",
                "ReadTimeout",
                "ReadError",
                "RemoteProtocolError",
            }:
                sample["unreceipted_bound"] = a * bound + b * cap
            if live or preset:
                data["attempts"] = attempt
                data["fallback_reason"] = sample["fallback_reason"]
                if sample["status"] == "ok":
                    data["answered_by"] = {
                        "provider": provider,
                        "model": sample.get("reported_model") or name,
                        "model_source": "receipt"
                        if sample.get("reported_model")
                        else "request",
                    }
            sample["ms"] = round(1000 * (monotonic() - start))
            model.samples.append(sample)
            logging.getLogger(__name__).info(
                "public writer %s %s", provider, sample["status"]
            )
    if rejected_query and not getattr(data.get("progress"), "published", False):
        # Only a single failed lookup can reach this branch. The executor
        # sees the same immutable state and returns a focused clarification.
        return rejected_query
    raise Rejected("unavailable")
