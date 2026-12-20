"""Keep policy, agenda and checked templates on their original internal vocabulary."""

from app.languages import REGIONAL
from dialogue.answers import Reply
from dialogue.indic import phrases
from dialogue.indic.caller import ANSWER_TRIM, canonical
from dialogue.indic_numbers import ASK, YES, Numbers
from voice.early import current_claim, current_opening


class Regional:
    def __init__(self):
        self.numbers = Numbers()
        self.language = None
        self.pending = None

    def step(
        self,
        call,
        cursor,
        action,
        value,
        words,
        *,
        speech=False,
        confidence=None,
        explicit=False,
    ):
        s = call.session
        k = s.language
        if k not in REGIONAL:
            raise ValueError
        if self.language != k:
            self.numbers = Numbers()
        self.language = k
        self.pending = s.pending
        if action != "turn":
            self.numbers = Numbers()
        if action == "turn":
            safe, clarification = self.numbers.hear(
                value, k, speech=speech, confidence=confidence
            )
            if not clarification:
                original = value
                value = canonical(safe, k, s, explicit)
                # Only the caller can accept an offer. A translation of a
                # question or refusal can otherwise become an isolated "yes".
                if (
                    call.accepts_offer(value)
                    and not call.accepts_offer(original)
                    and original.strip(ANSWER_TRIM) != YES[k]
                ):
                    value = "UNAVAILABLE"
                if value == "UNKNOWN_NUMBER":
                    self.numbers.retry = True
                    clarification = Reply(k, "clarify", ASK[k])
                elif value == "LANGUAGE":
                    clarification = Reply(k, "language", phrases.LANGUAGE[k])
                elif value == "UNAVAILABLE":
                    clarification = Reply(k, "clarify", phrases.GAP[k])
            if clarification:
                if s.pending or s.awaiting:
                    value = "cancel"
                else:
                    call.plan.reset()
                    action, value = "readback", clarification
        # Intermediates must not be spoken, logged as the call language,
        # or escape when a worker times out.
        token = current_claim.set(None)
        opening = current_opening.set(None)
        s.language = "en"
        try:
            return call._step(cursor, action, value, words=words)
        finally:
            s.language = k
            current_opening.reset(opening)
            current_claim.reset(token)
