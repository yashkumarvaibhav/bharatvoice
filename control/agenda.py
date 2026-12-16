"""One closed outcome per SIMULATED request. No caller text in event records."""

from dialogue.questions import Question, split

STATES = {
    "answered",
    "clarify",
    "waiting_verification",
    "waiting_confirmation",
    "transferred",
    "failed",
}


def omissions(caller, items):
    """Independent caller-side floor, including a provider that returned no usable parts."""
    spans = split(caller)
    if len(items) >= len(spans):
        return []
    remaining = list(spans)
    for item in items:
        words = set(item.text.split())
        best = max(
            remaining,
            key=lambda s: (
                s.topic == item.topic,
                len(words.intersection(s.text.split())),
            ),
        )
        remaining.remove(best)
    return remaining


def snapshot(items, phase):
    events = []
    for item in items:
        base = item.event()
        state = item.state
        reason = item.failure
        if (
            state == "pending"
            and item.outcome == "pending"
            and phase not in {"verify", "confirm", "clarify"}
        ):
            state, reason = "failed", "unprocessed"
        if state == "pending":
            state = {
                "verify": "waiting_verification",
                "confirm": "waiting_confirmation",
            }.get(phase, "clarify")
        if state == "language":
            state = "answered"
        if state == "transferred" and phase != "acknowledged":
            state = "clarify" if phase == "handoff" else "failed"
            reason = "unconfirmed"
        if state in {"waiting_verification", "waiting_confirmation"} and phase not in {
            "verify",
            "confirm",
        }:
            state, reason = "failed", "verification_interrupted"
        if state not in STATES:
            reason = {
                "cancelled": "cancelled",
                "transfer_pending": "receipt_pending",
            }.get(state, "unresolved")
            state = "failed"
        if state == "failed":
            base["reason"] = reason or "processing_failure"
        base["state"] = state
        parts = item.parts or (item.topic,)
        for j, part in enumerate(parts, 1):
            number = item.number if len(parts) == 1 else f"{item.number}.{j}"
            events.append(base | {"number": number, "topic": part})
    validate(events)
    return events


def validate(events):
    ids = [e["number"] for e in events]
    if (
        not ids
        or len(ids) != len(set(ids))
        or any(
            e["state"] not in STATES or e["state"] == "failed" and not e.get("reason")
            for e in events
        )
    ):
        raise ValueError("Incomplete or duplicate question outcomes")


def unavailable(text, reason):
    items = split(text) if text else [Question(1, "", False, "control request")]
    for item in items:
        item.outcome = "failed"
        item.failure = reason
    return snapshot(items, "unavailable")
