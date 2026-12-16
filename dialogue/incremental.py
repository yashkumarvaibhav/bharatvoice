"""Whole-rupee portions of the pinned SIMULATED savings schedule."""

from dialogue.answers import Reply, approved_passages, say
from dialogue.queries import rows
from dialogue.row_speech import choose
from dialogue.teams import ACCOUNTS


def rate_label(row, lang):
    """Spoken qualifier and annual rate for a single portion only."""
    residency = row["conditions"]["residency"]
    label = row["variant"] if residency == "domestic" else residency.upper()
    rate = f"{row['value']:.2f}%"
    return choose(
        lang,
        f"{label} savings at {rate} per annum",
        f"{label} बचत पर {rate} सालाना",
        f"{label} savings par {rate} saalana",
    )


def portions(amount, residency):
    group = sorted(
        (r for r in rows("savings") if r["conditions"]["residency"] == residency),
        key=lambda r: r["conditions"].get("amount_min", 0),
    )
    consumed = 0
    selected = []
    for row in group:
        c = row["conditions"]
        # The table is indexed in inclusive whole rupees. The next slab
        # starts at max+1. Only the excess over that boundary earns its rate.
        if (
            c.get("amount_min", 0) != consumed
            or row["unit"] != "%"
            or "amount_max" not in c
        ):
            return []
        end = c["amount_max"] + 1
        portion = min(amount, end) - consumed
        if portion > 0:
            selected.append((row, portion))
        if amount < end:
            return selected
        consumed = end
    return []


def assistance(lang):
    # A queued question remains an offer. A writer-declared gap would
    # immediately close a single-team call before the caller can choose.
    return say(
        lang,
        "clarify",
        "I can't confirm that savings interest calculation.",
        "मैं इस बचत ब्याज की गणना की पुष्टि नहीं कर सकती।",
        "Main savings interest ki yeh calculation confirm nahi kar sakti.",
        ACCOUNTS,
    )


def savings(entry, lang):
    from dialogue.query_executor import Result

    if entry.query.fact == "total":
        # The publication supplies annual rates but no accrual convention.
        return Result(assistance(lang))
    lines = []
    ids = []
    citations = {}
    for m in entry.members:
        amount = m.get("amount")
        residency = m.get("residency")
        if type(amount) != int or residency not in ("domestic", "nre", "nro"):
            return Result(assistance(lang))
        parts = portions(amount, residency)
        if not parts:
            return Result(assistance(lang))
        lines.append(
            choose(
                lang,
                f"For ₹{amount:,}, the rates apply in portions.",
                f"₹{amount:,} पर ब्याज अलग-अलग हिस्सों में लगता है।",
                f"₹{amount:,} par byaaj alag-alag hisson mein lagta hai.",
            )
        )
        for i, (row, part) in enumerate(parts):
            which = (
                choose(lang, "First", "पहले", "Pehle")
                if not i
                else choose(lang, "Next", "अगले", "Agale")
            )
            lines.append(
                f"{which} ₹{part:,} — {rate_label(row, lang)}"
                + ("।" if lang == "hi" else ".")
            )
            ids.append(row["id"])
            for pid in row["source_passages"]:
                citations[pid] = approved_passages()[pid]
    text = " ".join(lines)
    return Result(
        Reply(lang, "answer", text, citations=tuple(citations.values())),
        tuple(ids),
        text,
    )
