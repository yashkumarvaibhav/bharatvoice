"""At most one recovery of one missing public part, before speech commitment."""

from time import monotonic

import httpx
import psycopg

from dialogue.grounding import Rejected
from kb import compact


def recover(model, parts, data, diag, complete, instruction, schema):
    if (
        "compact" not in data
        or getattr(model, "comparison_writer", None)
        or data.get("attempts", 1) > 1
        or data.get("no_recovery")
    ):
        return parts
    ids = diag["evidence_ids"]
    for i, p in enumerate(parts):
        if p.get("type") != "not_in_kb" or p.get("claims"):
            continue
        span = p["question"].strip().casefold().strip("?।.")
        if not span or span not in data["caller"]:
            continue
        query = compact.missing_fact(span, ids, data["conditions"])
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
            retry = data | {"caller": span, "compact": evidence, "recovery": True}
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
