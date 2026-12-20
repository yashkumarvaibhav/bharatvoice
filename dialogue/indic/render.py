"""Apply regional copy only after policy and evidence validation."""

import re
from dataclasses import replace

from dialogue.answers import grounded_numbers
from dialogue.indic import phrases as p
from dialogue.indic.catalogue import catalogue
from dialogue.indic.personal import UNKNOWN, change, read
from dialogue.indic.translation import translate
from dialogue.indic_numbers import ASK, RIGHT
from dialogue.recommendations import EN, SOURCES


def public(reply, k, model):
    # Match the entire validated bundle, including every source, before
    # substituting fixed regional recommendation wording.
    for key, words in EN.items():
        if (
            reply.text
            == words.format(team=reply.queue or "General")
            + (" " + EN["quote"] if key in ("personal", "housing") else "")
            and [r["id"] for r in reply.citations] == SOURCES.get(key, "").split()
        ):
            text = catalogue(key, k, reply.queue or "General")
            if grounded_numbers(text, reply.citations):
                return text
    from dialogue.regional_terms import localized

    if fixed := localized(reply, k):
        return fixed
    if reply.citations:
        return translate(model, k, reply.text, sources=reply.citations)


def localize(reply, k, session, pending, protected):
    def result(text):
        return replace(reply, language=k, text=text)

    kind = reply.kind
    team = reply.queue or "General"
    offer = p.OFFER[k].format(team=team)
    text = reply.text
    if text in (p.LANGUAGE[k], ASK[k], p.CLARIFY[k], p.GAP[k]) or text.endswith(
        RIGHT[k]
    ):
        return result(text)
    if kind == "acknowledged":
        return result(p.ACK[k].format(team=team))
    if kind == "receipt_pending":
        return result(p.RECEIPT[k].format(team=team))
    if kind == "verify":
        return result(
            (p.FAILED[k] + " " if "failed" in text or "expired" in text else "")
            + p.VERIFY[k]
        )
    if kind == "confirm":
        return result(change(k, *session.pending) if session.pending else p.PENDING[k])
    if kind == "applied" and pending:
        return result(change(k, *pending, applied=True))
    if kind == "pending" or kind == "applied":
        return result(p.PENDING[k] + " " + offer)
    if kind == "cancelled":
        return result(p.CANCEL[k])
    if kind == "language":
        return result(p.LANGUAGE[k])
    if "Verification locked" in text:
        return result(p.LOCKED[k] + " " + offer)
    if reply.reason in ("owner", "secret", "number", "override"):
        return result(p.DENY[k] + " " + offer)
    if session.labels and kind == "clarify":
        return result(p.SELECT[k] + " " + ", ".join(session.labels))
    if kind == "read" or protected:
        return result(read(text, k) + (" " + offer if reply.queue else ""))
    if reply.citations or kind in {"answer", "clarify"}:
        if rendered := public(reply, k, session.provider):
            return result(rendered)
        if reply.citations:
            return replace(
                reply, kind="clarify", language=k, text=p.GAP[k], citations=()
            )
    if kind == "handoff":
        if "not blocked" in text:
            return result(p.PENDING[k] + " " + offer)
        return result(
            (p.GAP[k] + " " if reply.public_gap or "verify that" in text else "")
            + offer
        )
    if re.search("debit or credit|credit or debit", text, re.IGNORECASE):
        return result(p.CARD[k])
    if re.search("temporar.*permanent", text, re.IGNORECASE):
        return result(p.TEMP[k] + " / " + p.PERM[k] + "?")
    if "date" in text and "amount" in text:
        return result(
            p.SELECT[k] if session.labels else UNKNOWN[k] + " " + p.CLARIFY[k]
        )
    return result(p.CLARIFY[k] + (" " + offer if reply.queue else ""))
