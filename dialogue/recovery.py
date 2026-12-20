"""One bounded recovery for missing public evidence or a collapsed mixed plan."""

import re
from time import monotonic

import httpx
import psycopg

from dialogue import bound
from dialogue.call_state import update
from dialogue.grounding import Rejected
from dialogue.operations import HEDGE
from dialogue.questions import ACTION, split
from kb import compact
from kb.retrieve import canonical


def visible_tariff(span, frame, ids, previous=()):
    """Only a uniquely identified published attribute can fill a collapsed gap."""
    q = canonical(span)
    if (
        HEDGE.search(q)
        or ACTION.search(q)
        or re.search(
            r"waiv|penalty|tax|discount|gift|reward|(?:special|new|promotional) offer|eligib|renew|छूट|जुर्माना|उपहार",
            q,
        )
    ):
        return None
    rows = bound.index()[0]
    attrs = bound.intent_attributes(q)
    if (
        not attrs
        and previous
        and re.search(
            r"\b(?:month|year|day|tenure|amount|lakh|crore|callable)\b|अवधि|रकम", q
        )
    ):
        attrs = {
            rows[i]["attribute"]
            for i in previous
            if rows[i]["product"] in ("fd", "fcnr")
        }
    if len(attrs) != 1 or len(frame.get("products", ())) != 1:
        return None
    product = frame["products"][0]
    pool = [
        r
        for r in rows.values()
        if r["product"] == product and r["attribute"] in attrs and r["effective_date"]
    ]
    allowed = bound.scope(pool, frame)
    if len(allowed) == 1 and (ids is None or allowed[0]["source_passages"][0] in ids):
        return {
            "question": span,
            "type": "public",
            "status": "answered",
            "claims": [{"row_id": allowed[0]["id"], "_omitted": True}],
        }
    return None


def fee_followup(caller, frame, previous):
    """Resolve a price-only fragment against the last checked schedule."""
    from dialogue.calculation import quantity, requested
    from dialogue.rewrite import private_query

    if (
        not previous
        or private_query(caller)
        or ACTION.search(caller)
        or HEDGE.search(caller)
    ):
        return []
    rows = bound.index()[0]
    prior = [rows[rid] for rid in previous]
    products = {(r["product"], r["attribute"]) for r in prior}
    if len(products) != 1:
        return []
    product, attr = products.pop()
    if product not in ("credit card", "debit card") or (
        frame.get("products") and product not in frame["products"]
    ):
        return []
    attrs = bound.intent_attributes(canonical(caller))
    if attrs and attr not in attrs:
        return []
    if requested(caller) == "sum":
        units = [r for r in prior if quantity(r, caller) > 1]
        if len(units) == 1 and bound.applicable(units[0], frame):
            return units
    if not re.search(r"\b(?:free|also|too|fee|bhi|same)\b|मुफ्त|मुफ़्त|फ्री|भी", caller):
        return []
    if not frame.get("variants") or re.search(
        r"waiver|eligib|condition|limit|delivery|reward|insurance|छूट|बीमा", caller
    ):
        return []
    pool = [
        r
        for r in rows.values()
        if r["product"] == product and r["attribute"] == attr and r["effective_date"]
    ]
    matches = bound.scope(pool, frame)
    return matches if len(matches) == 1 else []


def partition_gap(parts, data, diag, previous):
    """One unsupported proposal cannot own several independent caller requests.
    Leave private spans as gaps for Control's local capability check.
    """
    if len(parts) > 1:
        result = []
        for part in parts:
            text = part["question"].strip().casefold().strip(" ?।.")
            if (
                part.get("type") == "not_in_kb"
                and not part.get("claims")
                and text
                and text in data["caller"]
                and len(split(text)) > 1
            ):
                result.extend(
                    partition_gap([part], data | {"caller": text}, diag, previous)
                )
            else:
                result.append(part)
        return result
    if not parts or parts[0].get("type") != "not_in_kb" or parts[0].get("claims"):
        return parts
    caller = data["caller"]
    spans = split(caller)
    if len(spans) == 1:
        if (
            not data["followup"]
            or spans[0].private
            or any(
                "uncertain" in a["status"].values()
                for a in data.get("request", {}).get("alternatives", [])
            )
        ):
            return parts
        row = visible_tariff(
            caller, data["conditions"], diag.get("evidence_ids"), previous
        )
        if row:
            diag["gap_resolution"] = "visible_tariff"
            return [row]
        return parts
    if any(ACTION.search(s.text) for s in spans):
        return parts
    result = []
    for s in spans:
        gap = parts[0] | {"question": s.text}
        if s.private:
            result.append(gap)
            continue
        row = visible_tariff(s.text, update({}, s.text), diag.get("evidence_ids"))
        result.append(row or gap)
    diag["partitioned_gap"] = len(result)
    if (
        any(s.private for s in spans)
        and sum(not s.private for s in spans) >= 2
        and not any(p.get("claims") for p in result)
    ):
        diag["public_replan"] = True
    return result


def replan_public(model, parts, data, diag, complete, instruction, schema):
    """A collapsed mixed opening needs a separate verdict per public span.
    Reuse the visible evidence. A failed retry leaves these spans open.
    """
    positions = {
        i: p["question"]
        for i, p in enumerate(parts)
        if p.get("type") == "not_in_kb"
        and p["question"] in data["caller"]
        and not split(p["question"])[0].private
    }
    if len(positions) < 2:
        return parts
    result = list(parts)
    for i, text in positions.items():
        result[i] = {"question": text, "type": "public", "status": "clarify"}
    if data["deadline"] - monotonic() < 1:
        return result
    retry = data | {
        "caller": "? ".join(positions.values()) + "?",
        "recovery": True,
        "conditions": {},
    }
    retry.pop("request", None)
    diag.update(retries=1, recovery="public_spans")
    try:
        if (race := getattr(model, "race", None)) and not race.claim("recovery"):
            return result
        answers = complete(model, "writer", instruction, retry, schema, 1200)["parts"]
        diag["recovery_provider"] = retry.get("answered_by")
        for i, text in positions.items():
            match = [
                p for p in answers if p["question"].strip(" ?।.").casefold() == text
            ]
            if len(match) != 1 or match[0].get("type", "public") not in (
                "public",
                "not_in_kb",
                "clarify",
            ):
                continue
            if all(
                (c.get("passage_id") or c.get("row_id", "").split(":")[0])
                in diag["evidence_ids"]
                for c in match[0].get("claims", [])
            ):
                result[i] = match[0] | {"question": text}
    except (
        ValueError,
        KeyError,
        TypeError,
        TimeoutError,
        RuntimeError,
        httpx.HTTPError,
    ) as exc:
        diag["recovery_failure"] = type(exc).__name__
    return result


def recover(model, parts, data, diag, complete, instruction, schema):
    if (
        "compact" not in data
        or getattr(model, "comparison_writer", None)
        or data.get("attempts", 1) > 1
        or data.get("no_recovery")
    ):
        return parts
    if diag.get("public_replan"):
        return replan_public(model, parts, data, diag, complete, instruction, schema)
    ids = diag["evidence_ids"]
    for i, p in enumerate(parts):
        if p.get("type") != "not_in_kb" or p.get("claims"):
            continue
        span = p["question"].strip().casefold().strip("?।.")
        if not span or span not in data["caller"]:
            continue
        frame = update({}, span) if diag.get("partitioned_gap") else data["conditions"]
        query = compact.missing_fact(span, ids, frame)
        if not query:
            continue
        diag["recovery"] = "missing_fact"
        # An exhausted budget or a failed search cannot establish absence.
        fallback = {"type": "clarify", "question": span, "status": "clarify"}
        try:
            deadline = data["deadline"]
            if deadline - monotonic() < 3:
                raise TimeoutError
            evidence, added = compact.recover_compact(model, query, ids, deadline)
            diag["recovery_ids"] = added
            if not added or not evidence or deadline - monotonic() < 1:
                raise Rejected("no evidence")
            retry = data | {
                "caller": span,
                "compact": evidence,
                "recovery": True,
                "conditions": frame,
            }
            if diag.get("partitioned_gap"):
                retry.pop("request", None)
            if (race := getattr(model, "race", None)) and not race.claim("recovery"):
                raise Rejected("recovery slot used")
            diag["retries"] = 1
            repaired = complete(model, "writer", instruction, retry, schema, 1200)[
                "parts"
            ]
            if len(repaired) != 1 or repaired[0].get("type", "public") not in (
                "public",
                "not_in_kb",
                "clarify",
            ):
                raise Rejected("recovery shape")
            for c in repaired[0].get("claims", []):
                pid = c.get("passage_id") or c.get("row_id", "").split(":")[0]
                if pid not in added:
                    raise Rejected("unseen recovery source")
            fallback = repaired[0] | {"question": span}
            diag["recovery_provider"] = retry.get("answered_by")
        except (
            ValueError,
            KeyError,
            TypeError,
            TimeoutError,
            RuntimeError,
            httpx.HTTPError,
            psycopg.Error,
        ) as exc:
            diag["recovery_failure"] = type(exc).__name__
        return [*parts[:i], fallback, *parts[i + 1 :]]
    return parts
