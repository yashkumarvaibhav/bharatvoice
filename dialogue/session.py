"""One serial SIMULATED text session. The trusted adapter owns identity and keypad events."""

import re
import unicodedata
from collections.abc import Callable
from copy import copy
from dataclasses import replace
from datetime import date, timedelta

from app.contracts import Action, Closed, Decision, Entities, Intent
from dialogue.actions import NEG, REPEAT, UNSUPPORTED, channel_change, describe
from dialogue.amounts import HISTORY, STRICT, WEEK, mention, scoped_digits
from dialogue.answers import (
    Language,
    Reply,
    answer,
    block_question,
    dispute_offer,
    gap,
    say,
)
from dialogue.budget import Limit
from dialogue.coverage import offer_question
from dialogue.llm import READ, Deadline, Model, Provider, Understanding
from dialogue.refusals import forbidden, refusal
from dialogue.rewrite import (
    clear_route,
    existing_read,
    private_evidence,
    private_query,
    product_terms,
    prospective,
    public_question,
    public_service,
    public_terms,
    rewrite,
)
from dialogue.wording import render, render_refusal
from kb.phrasing import normalise
from kb.search import TERM, months, topic
from voice.timing import current, mark


class Request(Closed):
    intent: Intent
    entities: Entities = Entities()
    action: Action | None = None


# Only an adjacent monetary label or duration unit protects a numeric span.
PUBLIC_UNIT = (
    r"(?:[₹$]|(?<![a-z])(?:rs\.?|inr|rupees?|rupay[ae]|dollars?|usd|eur|gbp|cad|"
    r"lakhs?|crores?|amount|deposit|transfer|fee|balance|months?|years?|days?|"
    r"saal|mahine|din)(?![a-z])|रुपये?|रुपया|डॉलर|लाख|करोड़|राशि|रकम|जमा|"
    r"ट्रांसफर|शुल्क|बैलेंस|महीने?|महीनों|साल|वर्ष|दिन)"
)
PUBLIC_NUMBER = re.compile(r"(?<![\d,])(?:\d{1,3}(?:,\d{2})*,\d{3}|\d{5,7})(?!\d|,\d)")


def redact(raw):
    # Discard the entire turn, including any adjacent instruction.
    q = unicodedata.normalize("NFKC", raw).casefold()
    # "not paid" spans a false OTP marker when spaces are removed.
    # Only exempt the two complete words. Other markers still void the turn.
    compact = re.sub(r"[\W_]+", "", re.sub(r"\bnot +paid\b", "unpaid", q))
    if any(
        marker in compact or marker in q
        for marker in (
            "otp",
            "password",
            "passcode",
            "cvv",
            "पिन",
            "पासवर्ड",
            "ओटीपी",
            "सीवीवी",
            "securitycode",
            "verificationcode",
            "पासकोड",
            "सत्यापनकोड",
            "सुरक्षाकोड",
            "वेरिफिकेशनकोड",
            "सिक्योरिटीकोड",
        )
    ) or re.search(r"\bp[\W_]*i[\W_]*n\b|\bpin\d", q):
        return ""
    if re.search(
        r"(?:सत्यापन|सुरक्षा|वेरिफिकेशन|सिक्योरिटी|पास)\s*(?:का\s*)?कोड|ओ\s*टी\s*पी|सी\s*वी\s*वी|(?:\bcode\b|कोड)\s*(?:is |hai |है )?\d",
        q,
    ):
        return ""
    q = scoped_digits(q)
    prices = []
    marker = "\0"
    while marker in q:
        marker += "\0"
    if not forbidden(q) and not re.search(
        r"ending|digits?|number|last four|आखिरी|नंबर|अंक|account id|customer id", q
    ):
        from kb.rate_slots import public_amount

        def protect_price(match):
            before, after = q[: match.start()], q[match.end() :]
            if (
                re.search(r"\d[ -]+$", before)
                or re.match(r"[ -]+\d", after)
                or not (
                    re.search(PUBLIC_UNIT + r"\s*$", before)
                    or re.match(r"\s*" + PUBLIC_UNIT, after)
                )
            ):
                return match[0]
            prices.append(match[0])
            return marker

        if not private_query(q):
            q = re.sub(
                r"₹\s*(?:\d{1,2},(?:\d{2},){0,2}\d{3}|\d{3},\d{3}|[1-9]\d{4,6})(?![\d,]|\.\d|[ -]+\d)",
                public_amount,
                q,
            )
        q = PUBLIC_NUMBER.sub(protect_price, q)
    if re.search(r"₹\s*\d{1,3},\d{2},\d{2},\d{3}", q):
        q = re.sub(r"₹\s*\d{1,3},\d{2},\d{2},\d{3}", " crore amount ", q)
    q = re.sub(r"₹\s*\d{2,3}(?:,\d{2})*,\d{3}(?!\d)", " amount ", q)
    if re.search(
        r"(?:\d[\W_]*){5}|(?:\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ek|do|teen|char|paanch)\b\W*){4}",
        q,
    ):
        return ""
    if re.search(
        r"(?:एक|दो|तीन|चार|पाँच|पांच|छह|सात|आठ|नौ|शून्य)(?:[ ,.-]+(?:एक|दो|तीन|चार|पाँच|पांच|छह|सात|आठ|नौ|शून्य)){3}",
        q,
    ):
        return ""
    if prices:
        parts = q.split(marker)
        q = parts[0] + "".join(
            price + part for price, part in zip(prices, parts[1:], strict=True)
        )
    return q.strip()


LABEL = re.compile(r"[0-9]{4}")
SWITCH = re.compile(r"\b(english|hinglish|hindi)\b|अंग्रेज़ी|अंग्रेजी|हिंदी|हिन्दी|हिंग्लिश")
CORRECT = re.compile(
    r"\b(?:sorry|instead|actually|i meant|correction|rather|galat|nahi)\b|नहीं[,।]|मतलब"
)
STOP = re.compile(
    r"\b(?:stop|wait|cancel|pause|never mind|nevermind|ruko|mat|no|don't|don’t|do not)\b|रुक|रद्द|मत करो"
)
BLOCK = re.compile(r"\bblock(?:ed|ing)?\b|खो गया|ब्लॉक|kho gaya|\blost\b")
ORDINAL = [
    r"\b(?:first|pehla|pehle)\b|पहल",
    r"\b(?:second|dusra|doosra)\b|दूसर",
    r"\b(?:third|teesra)\b|तीसर",
]


def explicit_read(q):
    """Plural savings balances or one outstanding loan, with no mixed scope."""
    if re.search(
        NEG
        + r"|\b(?:or|and|other|not|except|only|credit|debit|block|card|total|available|minimum|fee|hold|highest|filter|emi|statement|payment|deposits?)\b|और|या फिर|सिर्फ|कार्ड|ब्लॉक|ब्याज|किस्त|न्यूनतम|कुल|\d{3}",
        q,
    ):
        return None
    if (
        re.search(r"\bboth\b|दोनों", q)
        and re.search(r"\baccounts?\b|खात|अकाउंट", q)
        and re.search(r"\bbalances?\b|बैलेंस", q)
        and not re.search(r"loan|लोन|salary|वेतन", q)
    ):
        return "balances"
    if (
        re.search(r"\b(?:my|mera|mere|meri) loan\b|(?:मेरे|मेरी|मेरा) (?:loan|लोन|ऋण)", q)
        and re.search(r"\boutstanding\b|बाकी|बकाया", q)
        and not re.search(r"both|दोनों|account|खात|foreclos|close|pay|चुका", q)
    ):
        return "loan_outstanding"
    return None


def corrected_ending(q):
    """An explicit retraction between two scoped endings resolves a single target."""
    labels = LABEL.findall(q)
    if len(labels) != 2 or labels[0] == labels[1]:
        return None
    if not re.search(
        r"\bending (?:in )?\d{4}[, ]+(?:nahi|sorry|i meant|actually)[, ]+ending (?:in )?\d{4}\b",
        q,
    ):
        return None
    if len(CORRECT.findall(q)) != 1 or re.search(
        r"\b(?:both|and|or|except|instead|never|not|cancel|wait)\b", q
    ):
        return None
    return labels[1]


class Session:
    def __init__(
        self,
        submit: Callable[[Request], Decision],
        language: Language = "en",
        today: date | None = None,
        provider: Provider | None = None,
    ):
        self.submit = submit
        self.provider = provider
        self.planned_read = None
        self.cascade = False
        self.previous_public = ""
        from dialogue.tariffs import PublicHistory

        self.public_history = PublicHistory()
        self.model_used = False
        self.timed_out = False
        self.parsed = self.last_kind = self.last_result = None
        self.keep = ""
        self.language = language
        self.detected = None
        self.today = today
        self.active = None
        self.paused = None
        self.pending = None
        self.labels = ()
        self.asking = None
        self.card = None
        self.duration = None
        self.target = None
        self.context = None
        self.fd_months = self.residence = None
        self.awaiting = False
        self.uncertain = False
        self.variants = {}
        self.last_public = self.interrupted = None
        self.return_offered = False

    def say(self, *args):
        return say(self.language, *args)

    def clear(self):
        self.paused = None
        self.active = self.pending = self.asking = None
        self.card = self.duration = self.target = self.context = None
        self.fd_months = self.residence = None
        self.labels = ()
        self.awaiting = False

    def offer(self, queue):
        self.clear()
        return gap(self.language, queue)

    def ask(self, key, en, hi, mix, queue="Customer Support"):
        if self.asking == key:
            return replace(self.offer(queue), reason="Repeated confusion")
        self.asking = key
        return self.say("clarify", en, hi, mix)

    def cancel(self):
        self.clear()
        try:
            result = self.submit(Request(intent="cancel"))
            self.uncertain = (
                not isinstance(result, Decision) or result.code != "CANCELLED"
            )
        except (TimeoutError, ConnectionError):
            self.uncertain = True
        if self.uncertain:
            return self.offer("Cards")
        return self.say(
            "cancelled",
            "Pending request cancelled.",
            "लंबित अनुरोध रद्द हुआ।",
            "Pending request cancel ho gayi.",
        )

    def fast_request(self, q):
        """Dry-run rules against a detached copy with no submission capability."""
        if (
            re.search(
                r"\b(?:and also|instead|except|both|either|or|other|second|available|ledger|separately)\b|दोनों|दूसर|अलग|या फिर",
                q,
            )
            and not self.labels
            and not explicit_read(q)
        ):
            return None
        if (len(LABEL.findall(q)) > 1 and not corrected_ending(q)) or (
            STOP.search(q) and not channel_change(q, None)
        ):
            return None
        probe = copy(self)
        probe.provider = None
        requests = []

        def intercept(req):
            requests.append(req)
            return Decision(code="DENIED_UNVERIFIED")

        probe.submit = intercept
        token = current.set(None)
        try:
            reply = probe._turn(q)
        finally:
            current.reset(token)
        # The detached pass has already found a safe missing card slot.
        # Re-run the rules on the real session, never adopt detached state.
        if (
            not requests
            and reply.kind == "clarify"
            and probe.asking in {"kind", "duration"}
            and not LABEL.search(q)
            and not re.search(NEG + "|" + UNSUPPORTED, q)
        ):
            return reply
        if len(requests) != 1:
            return None
        req = requests[0]
        if len(LABEL.findall(q)) > 1 and req.entities.last4 != corrected_ending(q):
            return None
        if req.intent == "cancel":
            return None
        if req.intent == "balance" and not (
            clear_route(q, self.context) == "balance" or req.entities.last4
        ):
            return None
        if req.intent in ("emi_due", "due_first") and not re.search(
            r"due|date|तारीख", q
        ):
            return None
        return req

    def understand(self, q, *, retrieval=False):
        if (
            self.model_used
            or self.product_model
            or not self.provider
            or not q
            or self.uncertain
            or len(q) > 600
        ):
            return None
        if LABEL.search(q) and not (
            self.labels
            or re.search(
                r"ending|ends in|last four|वाले|वाला|अंतिम|आखिरी|₹|rupee|रुप|above|[,]|[0-9] years",
                q,
            )
        ):
            return None
        if self.cascade and not retrieval and self.fast_request(q):
            mark("fast_request")
            return None
        state = {
            k: v
            for k, v in {
                "language": self.language,
                "labels": self.labels,
                "asking": self.asking,
                "pending": self.active.intent if self.active else self.context,
                "action": self.active.action if self.active else self.duration,
                "card": self.card,
                "last": self.last_kind,
                "target": self.active.entities.last4 if self.active else self.target,
                "tenure_months": self.fd_months,
                "residence": self.residence,
            }.items()
            if v
        }
        try:
            self.model_used = True
            mark("llm_start")
            try:
                proposal = self.provider.propose(q, state)
            finally:
                mark("llm_end")
            if not isinstance(proposal, Understanding):
                return None
            if (
                proposal.last4
                and proposal.last4 not in self.labels
                and proposal.last4 not in q
            ):
                return None
            return proposal
        except Limit:
            raise
        except Deadline:
            mark("deadline")
            self.timed_out = True
            return None
        except Exception:  # noqa: BLE001 - isolate provider failures
            # Provider errors may contain private payloads. Fail over without logging.
            return None

    def decline(self, route, team="Customer Support"):
        self.clear()
        return refusal(self.language, route, team)

    def cut_public(self):
        """Keep only a previously checked public reply, never caller audio or a request."""
        if self.last_public and not (self.pending or self.awaiting):
            self.interrupted = self.last_public
            self.return_offered = False

    def turn(self, raw: str) -> Reply:
        self.model_used = False
        self.route = "rules"
        mark("rules_start")
        q = redact(raw)
        if (
            self.return_offered
            and self.interrupted
            and not (self.pending or self.awaiting or self.uncertain)
            and re.fullmatch(
                r"(?:yes|please do|go back|return to (?:the )?(?:first|earlier) answer|haan|haan ji|pehle wala|हाँ|हां|पहला जवाब)[.!?। ]*",
                q,
            )
        ):
            reply = self.interrupted
            self.parsed = None
            self.route = "return"
        else:
            reply = self._turn(raw)
        return self.finish(reply)

    def finish(self, reply):
        mark("template")
        self.last_kind = reply.kind
        if reply.reason in {"owner", "number", "secret", "override", "unknown"}:
            variant = self.variants.get(reply.reason, 0)
            self.variants[reply.reason] = 1 - variant
            rendered = render_refusal(reply, variant)
        else:
            rendered = render(reply, self.parsed.frame) if self.parsed else reply
        from dialogue.table_speech import render_table

        rendered = render_table(rendered)
        self.last_public = (
            rendered if rendered.kind == "answer" and rendered.citations else None
        )
        if (
            self.last_public
            and self.interrupted
            and not self.return_offered
            and self.interrupted.language == rendered.language
        ):
            self.return_offered = True
            question = {
                "en": "Would you like me to go back to the earlier answer?",
                "hi": "क्या मैं पहले वाला जवाब फिर से बताऊँ?",
                "hinglish": "Kya main pehle wala jawab phir se bataun?",
            }[rendered.language]
            rendered = replace(rendered, text=rendered.text + " " + question)
        else:
            self.interrupted = None
            self.return_offered = False
        mark("worded")
        return rendered

    def _turn(self, raw: str) -> Reply:
        q = redact(raw)
        self.timed_out = False
        self.keep = ""
        self.parsed = None
        self.amount = mention(q)
        self.public_intent = None
        if (
            q
            and re.fullmatch(rf"(?:{REPEAT})[?.! ।]*", q)
            and self.last_result
            and not self.uncertain
        ):
            return self.last_result
        self.last_result = None
        # Only an explicit preference changes the selected voice. A merchant,
        # product name or a single noisy detector tag is not sufficient.
        switches = list(SWITCH.finditer(q))
        if (
            switches
            and (
                not SWITCH.sub("", q).strip(" .,?!")
                or re.search(
                    r"\b(?:switch|speak|language|continue|please|mein|bolo|baat|reply|in english|in hindi|in hinglish)\b|में बोल|में बात|में बत|में कर",
                    q,
                )
            )
            and not re.search(
                r"(?:don['’]?t|do not) (?:switch|speak|reply|continue)|मत (?:बोल|बत|कर)|में नहीं",
                q,
            )
        ):
            name = switches[-1][0]
            self.language = (
                "hinglish"
                if name in ("hinglish", "हिंग्लिश")
                else "en"
                if name.startswith(("english", "अंग्रेज"))
                else "hi"
            )
            rest = SWITCH.sub("", q)
            if re.fullmatch(
                r"(?:can|we|switch|to|speak|continue|please|in|mein|me|bolo|karo|nahi|baat|अब|में|बात|करें|बोलो|बोलिए|[\s?.!,])*",
                rest,
            ):
                return self.say(
                    "language",
                    "Let's continue in English.",
                    "हिंदी में बात करते हैं।",
                    "Hinglish mein baat karte hain.",
                )
        denied = (
            "secret" if raw.strip() and (not q or q == "[redacted]") else forbidden(q)
        )
        cached = None
        if (
            self.cascade
            and isinstance(self.provider, Model)
            and q
            and not denied
            and not (
                self.pending
                or self.awaiting
                or self.labels
                or self.card
                or self.uncertain
                or self.context == "personal_fd"
            )
            and not private_query(q)
        ):
            from dialogue.public_cache import match

            if self.product_model and not switches:
                from dialogue.evidence import turn_language

                self.language = turn_language(q, self.language)
            cached = None if self.product_model else match(q, self.language)
        if cached:
            self.clear()
            self.public_history.append((q, cached.text))
            del self.public_history[:-8]
            self.route = "cache"
            mark("verified_cache")
            return cached
        general = (
            not (
                self.pending
                or self.awaiting
                or self.card
                or self.labels
                or self.uncertain
            )
            and self.context != "personal_fd"
            and prospective(q)
            and not existing_read(q)
        )
        if (
            denied == "owner"
            and self.product_model
            and not private_query(q)
            and re.search(r"\bfd\b|fixed deposit|एफडी", q)
            and re.search(r"rate|interest|दर|ब्याज", q)
        ):
            general = True
        if (
            self.product_model
            and product_terms(q)
            and not (
                self.pending
                or self.awaiting
                or self.card
                or self.labels
                or self.uncertain
                or LABEL.search(q)
                or BLOCK.search(q)
                or channel_change(q, None)
            )
        ):
            general = True
        # A prospective child's product can be described locally. Never expose
        # a relative's account, forward this to a writer or resume pending work.
        if (
            denied == "owner"
            and not (
                self.pending
                or self.awaiting
                or self.card
                or self.labels
                or self.uncertain
            )
            and re.search(r"for (?:my )?(?:daughter|son)|बेट[ीे] के लिए", q)
            and not re.search(r"balance|बैलेंस|block|ब्लॉक|transaction|लेनदेन|\d", q)
        ):
            from dialogue.recommendations import recommend

            fit = recommend(q, self.language)
            if fit and any(p["id"] == "casa-p401" for p in fit.citations):
                return fit
        if denied == "owner" and general:
            # Force the public-only branch. Never turn a third-party mention
            # into a private read, even if the writer abstains.
            denied = None
        if denied and not self.uncertain:
            if self.pending or self.awaiting:
                stopped = self.cancel()
                if self.uncertain or denied == "secret":
                    return stopped
            return self.decline(
                denied, "Fraud" if denied == "override" else "Customer Support"
            )
        if self.planned_read and not (
            self.pending or self.awaiting or self.uncertain or self.labels or self.card
        ):
            return self.send(self.planned_read)
        query = normalise(q)
        personal = (
            existing_read(q)
            if not (
                general or self.card or self.labels or self.pending or self.awaiting
            )
            else None
        )
        public = (
            bool(q)
            and not personal
            and (
                general
                or (
                    self.cascade
                    and isinstance(self.provider, Model)
                    and not (self.card or self.labels or private_query(q))
                    and (public_service(query) or public_terms(q))
                )
                or public_question(q, self.context)
                or (
                    not (self.card or self.labels or BLOCK.search(q))
                    and public_question(query, self.context)
                )
                or (
                    offer_question(q)
                    and not (
                        private_evidence(q)
                        or BLOCK.search(q)
                        or self.card
                        or self.labels
                    )
                )
            )
        )
        if (
            self.product_model
            and q
            and not (
                self.pending
                or self.awaiting
                or self.labels
                or self.card
                or self.asking
                or self.uncertain
                or personal
                or private_query(q)
                or private_evidence(q)
                or BLOCK.search(q)
                or STOP.search(q)
                or channel_change(q, None)
                or LABEL.search(q)
            )
        ):
            public = True
        # These dispute cues already take priority over model proposals below.
        # Leave cancellation, refusal and explicit human requests in their usual order.
        disputed = re.search(
            "recognise nahi|nahi kiya|unrecogn|didn't make|did not make|नहीं किया|dispute",
            q,
        )
        if not self.pending and not public and not disputed and not personal:
            self.parsed = self.understand(q)
            # A proposal cannot silently drop a caller-specified target.
            if (
                self.parsed
                and self.parsed.intent in READ
                and not self.parsed.last4
                and re.search(r"(?:ending|ends in|आखिरी|अंतिम) (?:in )?\d{4}", q)
            ):
                self.parsed = None
        if self.uncertain:
            return self.cancel()
        if not q:
            if self.pending or self.awaiting:
                return self.cancel()
            return self.ask(
                "safe",
                "Please repeat without private details.",
                "कृपया निजी जानकारी के बिना दोहराएँ।",
                "Private details ke bina repeat kijiye.",
            )
        if self.pending and re.search(
            r"^(?:cancel|never mind|रद्द)[, .]+(?:then |instead )?", q
        ):
            replacement = re.sub(
                r"^(?:cancel|never mind|रद्द)[, .]+(?:then |instead )?", "", q
            )
            if channel_change(replacement, None):
                q = replacement
        change = channel_change(q, self.parsed)
        if self.pending or self.awaiting and (CORRECT.search(q) or STOP.search(q)):
            # Spoken yes is never a confirmation. Any substantive turn voids a readback.
            stopped = self.cancel()
            if (
                self.uncertain
                or not change
                and not re.search(
                    "human|executive|agent|fraud|dispute|recognise|nahi kiya", q
                )
            ):
                return stopped
        if re.search("fraud|धोखा", q):
            return self.offer("Fraud")
        if re.search(
            "human|executive|agent|talk to a person|someone who can help|इंसान|प्रतिनिधि",
            q,
        ):
            self.clear()
            return replace(
                self.say(
                    "handoff",
                    "I can offer a transfer.",
                    "मैं ट्रांसफ़र का विकल्प दे सकती हूँ।",
                    "Transfer offer kar sakti hoon.",
                    "Customer Support",
                ),
                reason="Human requested",
            )
        if disputed:
            if "card" in q or "कार्ड" in q:
                self.clear()
                return dispute_offer(self.language)
            return self.offer("Payment Disputes")
        parsed = self.parsed
        if personal:
            return self.send(Request(intent=personal))
        if public:
            return self.product(q)
        if (
            self.product_model
            and re.search(r"\bboth balances\b|दोनों बैलेंस", q)
            and not self.fast_request(q)
        ):
            return self.ask(
                "balance_scope",
                "Which two accounts do you mean?",
                "आप किन दो खातों की बात कर रहे हैं?",
                "Aap kaun se do accounts ki baat kar rahe hain?",
            )
        if clear_route(q, self.context) == "balance":
            parsed = None
        elif (
            parsed
            and parsed.intent == "public"
            and not (self.card or self.labels or BLOCK.search(q) or change)
        ):
            return self.product(q, parsed)
        if (
            parsed
            and parsed.intent in READ
            and not parsed.action
            and not (
                self.labels
                or self.card
                or self.context == "personal_fd"
                or private_evidence(q)
            )
        ):
            parsed = None
        if (
            parsed
            and parsed.polarity == "read_only"
            and parsed.intent in {"debit_status", "pos_status", "switches"}
        ):
            return self.send(
                Request(
                    intent=parsed.intent, entities=Entities(last4=parsed.last4 or None)
                )
            )
        if change or re.search(
            r"\bunblock\b|अनब्लॉक|block.*(?:enable it again|दोबारा चालू)", q
        ):
            action, self.keep = change or ("unblock", "")
            if action == "read":
                return self.send(
                    Request(intent="pos_status" if "pos" in q else "switches")
                )
            if action == "cancel" or (action == "unblock" and re.search(NEG, q)):
                return self.cancel()
            if action == "handoff" or re.search(UNSUPPORTED, q):
                return self.offer("Cards")
            labels = LABEL.findall(q)
            if (
                len(labels) > 1
                or labels
                and not re.search("ending|वाले|वाला|अंतिम|ends in", q)
            ):
                return self.offer("Cards")
            return self.send(
                Request(
                    intent="debit_action",
                    action=action,
                    entities=Entities(last4=labels[0] if labels else None),
                )
            )
        if re.search(
            "permanent.*(?:mat|nahi).*temporar|temporar.*permanent (?:mat|nahi)", q
        ) and (BLOCK.search(q) or self.card):
            q = ("debit " if "debit" in q else "") + "temporary block"
        if (
            re.search(NEG, q)
            and re.search("card.*band|कार्ड.*बंद|block|ब्लॉक", q)
            and not re.search(r"ending [0-9]{4}.*ending [0-9]{4}", q)
        ):
            return self.cancel()
        if parsed and parsed.polarity == "cancel" and not self.card:
            return self.cancel()
        if (
            parsed
            and parsed.action
            and parsed.action.endswith("_block")
            and not BLOCK.search(q)
            and re.search("freeze|suspend|deactivate|रोक|बंद|band", q)
            and not self.card
            and re.search("debit|डेबिट", q)
            and not re.search(NEG + "|" + UNSUPPORTED, q)
        ):
            return self.send(
                Request(
                    intent="debit_action",
                    action=parsed.action,
                    entities=Entities(last4=parsed.last4 or None),
                )
            )
        if HISTORY.search(q) and STRICT.search(q):
            if (
                not self.amount
                or self.amount[0] != "filter"
                or not WEEK.search(q)
                or not self.today
                or re.search(
                    r"at least|or equal|not above|below|under|से कम|नहीं|\d+[.]\d", q
                )
                or parsed
                and parsed.role
                and (parsed.role, parsed.rupees) != self.amount
            ):
                return self.ask(
                    "filter",
                    "Which amount and date range should I check?",
                    "कितनी राशि और कौन सी तारीखें देखूँ?",
                    "Kaunsi amount aur dates check karun?",
                    "Accounts",
                )
            return self.send(
                Request(
                    intent="large_transactions",
                    entities=Entities(
                        above=self.amount[1],
                        start=self.today - timedelta(days=6),
                        end=self.today,
                    ),
                )
            )
        if parsed and not (
            self.labels
            or self.card
            or BLOCK.search(q)
            or STOP.search(q)
            and parsed.polarity != "read_only"
        ):
            if parsed.polarity == "cancel" or parsed.intent == "cancel":
                return self.cancel()
            if parsed.intent == "clarify" or parsed.clarify == "intent":
                return self.ask(
                    "intent",
                    "Which banking service do you need?",
                    "किस बैंकिंग सेवा की ज़रूरत है?",
                    "Kaunsi banking service chahiye?",
                )
            if parsed.intent == "greeting":
                return self.say(
                    "clarify",
                    "How can I help?",
                    "मैं कैसे मदद करूँ?",
                    "Main kaise help karun?",
                )
            if parsed.handoff and parsed.intent != "public":
                return self.offer(parsed.handoff)
            if (
                parsed.intent
                in READ
                - {"block", "retained_block", "debit_action", "large_transactions"}
                and not parsed.clarify
                and parsed.role != "filter"
            ):
                if parsed.intent in (
                    "salary_credit",
                    "upi_total",
                    "unclear_debit",
                    "upcoming",
                ):
                    if not self.today:
                        return self.offer("Accounts")
                    if parsed.intent == "salary_credit" and re.search(
                        "this month|इस महीने", q
                    ):
                        period = (self.today.replace(day=1), self.today)
                    elif parsed.intent == "upi_total" and re.search(
                        "this week|इस हफ्ते|इस सप्ताह", q
                    ):
                        period = (
                            self.today - timedelta(days=self.today.weekday()),
                            self.today,
                        )
                    elif parsed.intent == "unclear_debit" and re.search(
                        "yesterday|कल", q
                    ):
                        period = (self.today - timedelta(days=1),) * 2
                    elif parsed.intent == "upcoming" and parsed.days:
                        period = (
                            self.today,
                            self.today + timedelta(days=parsed.days - 1),
                        )
                    else:
                        return self.ask(
                            "dates", "Which dates?", "कौन सी तारीखें?", "Kaunsi dates?"
                        )
                    return self.send(
                        Request(
                            intent=parsed.intent,
                            entities=Entities(start=period[0], end=period[1]),
                        )
                    )
                entities = Entities(
                    last4=parsed.last4 or None,
                    slot=2 if parsed.intent == "secondary_balance" else None,
                )
                return self.send(Request(intent=parsed.intent, entities=entities))
        if re.search("permanent.*mat.*temporar", q) and not re.search(
            "credit|debit|क्रेडिट|डेबिट", q
        ):
            q = "temporary block"
        if (
            re.search(
                r"\b(?:cancel|wait|pause|stop|ruko|never mind|nevermind)\b|रुक|रद्द", q
            )
            or (STOP.search(q) or "नहीं" in q)
            and (self.card or BLOCK.search(q))
        ):
            return self.cancel()
        if (
            re.search("upi", q)
            and re.search("card|कार्ड", q)
            and re.search("deduct|कटे", q)
        ):
            if not self.today or not re.search("yesterday|कल", q):
                return self.offer("Payments")
            day = self.today - timedelta(days=1)
            return self.send(
                Request(intent="unclear_debit", entities=Entities(start=day, end=day))
            )
        if not (self.labels or self.card or BLOCK.search(q)) and (
            intent := explicit_read(q)
        ):
            return self.send(Request(intent=intent))
        if re.search("due", q) and "credit" in q:
            return self.send(Request(intent="due_first"))
        if "emi" in q:
            return self.send(
                Request(intent="emi_funding" if "bounce" in q else "emi_due")
            )
        if "salary" in q and "credit" in q:
            return self.send(Request(intent="salary_latest"))
        if self.context == "personal_fd" or re.search(r"\bfd\b|एफडी", q):
            for pattern, intent in [
                ("renew|नवीनी", "fd_renewal"),
                (r"\bmature|परिपक्व|maturity date", "fd_maturity"),
                ("receive|मिलेंगे|payout amount", "fd_payout"),
            ]:
                if re.search(pattern, q) and not TERM.search(q):
                    self.context = "personal_fd"
                    return self.send(Request(intent=intent))
        kind = topic(q)
        if kind in ("minimum", "benefits") and re.search(
            r"\b(this|my|mera|mere)\b|मेरे|इस", q
        ):
            selected = (
                self.active.entities
                if self.active
                and self.active.intent in {"balance", "benefits", "minimum"}
                and not CORRECT.search(q)
                and not re.search(r"\d|other|second|दूसर", q)
                else Entities()
            )
            return self.send(Request(intent=kind, entities=selected))
        if kind and not BLOCK.search(q):
            return self.product(q)
        if self.labels and "salary" in q:
            return self.ask(
                "salary",
                "Salary isn't marked. Which ending?",
                "वेतन खाता चिह्नित नहीं है। अंतिम चार अंक कौन से हैं?",
                "Salary marked nahi hai. Kaunsi ending?",
                "Accounts",
            )

        suffixes = re.findall(r"(?<!\d)[0-9]{4}(?!\d)", q)
        label = None
        if suffixes:
            if len(suffixes) > 1 and not CORRECT.search(q):
                return self.ask(
                    "target", "Which ending?", "अंतिम चार अंक कौन से हैं?", "Kaunsi ending?"
                )
            if (
                re.search(r"ending|last four|वाले|वाला|अंतिम|ends in", q)
                or self.labels
                and q in self.labels
            ):
                label = suffixes[-1]
            else:
                return self.offer("Customer Support")
        if (
            self.labels
            and self.active.action
            and (
                CORRECT.search(q)
                or STOP.search(q)
                or re.search("credit|permanent|temporar|different|नहीं", q)
            )
        ):
            return self.cancel()
        if self.labels and not BLOCK.search(q):
            if re.search(r"\bnot\b|nahi|नहीं", q):
                return self.offer("Cards" if self.active.action else "Accounts")
            positions = [i for i, p in enumerate(ORDINAL) if re.search(p, q)]
            if len(positions) == 1 and positions[0] < len(self.labels) and not label:
                label = self.labels[positions[0]]
            if (
                label in self.labels
                and len(positions) <= 1
                and (not positions or self.labels.index(label) == positions[0])
            ):
                return self.send(
                    self.active.model_copy(
                        update={
                            "entities": self.active.entities.model_copy(
                                update={"last4": label, "slot": None}
                            )
                        }
                    )
                )
            return self.offer("Cards" if self.active.action else "Accounts")
        if BLOCK.search(q) or self.card:
            if label and len(suffixes) > 1 and CORRECT.search(q):
                q = re.sub(r"nahi|नहीं", "", q)
            if re.search(
                r"\bnot\b|nahi|नही|नहीं|and transfer|and pay|payment|balance", q
            ):
                return self.offer("Cards")
            return self.block(q, label)
        if (
            re.search("balance|बैलेंस|पैस|money.*account|kitna.*khate", q)
            or label
            and re.search(
                r"\b(?:read|check|show) (?:me )?(?:the |my )?(?:savings )?account\b", q
            )
            or self.active
            and self.active.intent == "balance"
            and label
        ):
            return self.send(Request(intent="balance", entities=Entities(last4=label)))
        if re.search(r"rewards?|shopping|cashback", q) and "card" in q:
            return self.offer("Cards")
        if offer_question(q) or (
            not private_evidence(q)
            and len(q.split()) >= 3
            and re.search(r"[?？]|\bkya\b|क्या", q)
        ):
            return self.decline("unknown")
        if self.timed_out:
            return self.ask(
                "intent",
                "Which banking service do you need?",
                "किस बैंकिंग सेवा की ज़रूरत है?",
                "Kaunsi banking service chahiye?",
            )
        if self.asking:
            return replace(self.offer("Customer Support"), reason="Repeated confusion")
        from dialogue.personal import clarify_subject

        return clarify_subject(self, q)

    @property
    def product_model(self):
        return (
            self.cascade
            and isinstance(self.provider, Model)
            and self.provider.name == "openai"
        )

    def journey(self, q):
        return topic(normalise(q)) in {"compare", "liquidity"} and not re.search(
            r"minimum|न्यूनतम|कम से कम|senior|regular|rate|ब्याज|वरिष्ठ|\d", q
        )

    def product(self, q, proposal=None):
        """This branch cannot dispatch a private read, even on failed retrieval."""
        # Try the original constraints against the pinned bundle first.
        self.route = "public"
        original = q
        q = normalise(q)
        self.amount = mention(q) or self.amount
        if self.product_model:
            from dialogue.generation import propose
            from dialogue.teams import team

            if (
                self.model_used
                or (private_query(original) and not product_terms(original))
                or LABEL.search(original)
            ):
                return self.decline("unknown", team(original))
            from dialogue.evidence import turn_language

            if not SWITCH.search(original):
                self.language = turn_language(original, self.language)
            self.model_used = True
            self.route = "writer"
            parts = propose(
                self.provider,
                original,
                self.language,
                self.previous_public,
                self.public_history,
            )
            self.previous_public = original
            self.clear()
            self.parsed = None
            from dialogue.probe import offer, unique

            replies = [p.reply for p in parts if p.reply]
            gaps = list(dict.fromkeys(r.queue for r in replies if r.queue))
            lines = [r.text for r in replies if not r.queue]
            if not replies:
                from dialogue.routing import clarify

                return clarify(self.language)
            if any(r.kind == "clarify" for r in replies):
                gaps = []
            if gaps:
                lines.append(offer(self.language, gaps[0]).text)
            return Reply(
                self.language,
                "handoff"
                if gaps
                else "clarify"
                if any(r.kind == "clarify" for r in replies)
                else "answer",
                unique(lines),
                gaps[0] if gaps else None,
                tuple(c for r in replies for c in r.citations),
            )
        from dialogue.recommendations import recommend

        if fit := recommend(original, self.language, standalone=True):
            # Keep the rules-only follow-up slots and repeated-clarification guard.
            if topic(q) == "profile" and self.asking == "profile":
                return self.offer("Customer Support")
            self.clear()
            if topic(q) == "profile":
                self.asking = "profile"
            if topic(q) in {"fd", "liquidity"}:
                self.context, self.fd_months = "public_fd", months(q)
            return fit
        reply = copy(self).lookup(q)
        if reply.kind == "clarify" or reply.citations:
            return self.lookup(q)
        if proposal is None and self.parsed is None and not self.timed_out:
            proposal = self.understand(original, retrieval=True)
        if proposal and proposal.intent == "public" and proposal.terms:
            candidate = rewrite(q, proposal.terms)
            if candidate and candidate != q:
                expanded = copy(self).lookup(candidate)
                if expanded.citations:
                    return self.lookup(candidate)
        return self.decline("unknown", reply.queue or "Customer Support")

    def lookup(self, q):
        if (
            topic(q) == "fd"
            and re.search("saving|बचत", q)
            and re.search("difference|farak|antar|फ़र्क", q)
        ):
            q += " compare"
        kind = topic(q)
        if (
            self.context == "public_fd"
            and (
                TERM.search(q)
                or re.search(
                    r"earn|return|ब्याज|senior|regular|वरिष्ठ|\bnre\b|\bnro\b|domestic|payout|interest",
                    q,
                )
            )
            and not kind
        ):
            q = "fd " + q
            kind = "fd"
        if kind == "fd" and re.search(
            "policy|insurance|tax|tds|nominee|guarantee|documents|fees|renewal terms", q
        ):
            return self.offer("Deposits")
        if kind == "fd" and not BLOCK.search(q):
            term = months(q)
            residence = next(
                (k for k in ("nre", "nro", "domestic") if re.search(rf"\b{k}\b", q)),
                None,
            )
            if self.context == "public_fd":
                if (
                    not term
                    and self.fd_months
                    and not re.search(
                        r"months?|years?|days?|दिन|महीने|वर्ष|साल|mahine|saal", q
                    )
                ):
                    term = self.fd_months
                    q += f" {term} months"
                if not residence and self.residence:
                    residence = self.residence
                    q += " " + residence
            self.clear()
            reply = answer(q, self.language)
            if reply.citations:
                if (
                    self.amount
                    and self.amount[0] == "calculation_input"
                    and re.search("earn|ब्याज|return|interest|kitna", q)
                ):
                    self.public_intent = "fd_earnings"
                self.context = "public_fd"
                self.fd_months, self.residence = term, residence
            return reply
        if kind and not BLOCK.search(q):
            if kind == "profile" and self.asking == "profile":
                return self.offer("Customer Support")
            self.clear()
            if kind == "profile":
                self.asking = "profile"
            if kind in {"compare", "liquidity"}:
                self.context = "public_fd"
            self.public_intent = kind if kind in {"compare", "liquidity"} else None
            return answer(q, self.language)
        return self.offer(
            "Cards"
            if re.search("card|कार्ड", q)
            else "Deposits"
            if re.search(r"जमा|ब्याज|deposit|\bnre\b|\bnro\b", q)
            else "Customer Support"
        )

    def block(self, q, label):
        if re.search(
            r"credit|क्रेडिट|unblock|enable|disable|international|contactless|\bpos\b|ecom",
            q,
        ):
            return self.offer("Cards")
        if CORRECT.search(q):
            self.duration = self.target = None
        self.target = label or self.target
        if re.search("debit|डेबिट", q):
            self.card = "debit"
        if re.search("permanent|(?<!अ)स्थायी|hamesha", q):
            if re.search("temporar|अस्थायी", q):
                return self.offer("Cards")
            self.duration = "permanent_block"
        elif re.search("temporar|अस्थायी|कुछ समय", q):
            self.duration = "temporary_block"
        if self.card != "debit":
            self.card = "unknown"
            return self.ask(
                "kind",
                "Debit or credit card?",
                "डेबिट या क्रेडिट कार्ड?",
                "Debit card ya credit card?",
                "Cards",
            )
        if not self.duration:
            return self.ask(
                "duration",
                "Temporary or permanent block?",
                "अस्थायी या स्थायी रोक?",
                "Temporary ya permanent block?",
                "Cards",
            )
        return self.send(
            Request(
                intent="debit_action",
                action=self.duration,
                entities=Entities(last4=self.target),
            )
        )

    def resume(self):
        """Trusted adapter calls after independent verification. No proof enters dialogue."""
        if self.awaiting:
            return self.send(self.active)
        return self.offer("Customer Support")

    def send(self, request):
        # Allow deterministic refusals, cancellations and focused slot
        # questions after the deadline, never submit a guessed operation.
        if self.timed_out:
            return self.ask(
                "intent",
                "Which banking service do you need?",
                "किस बैंकिंग सेवा की ज़रूरत है?",
                "Kaunsi banking service chahiye?",
            )
        if not request.intent.startswith("fd_"):
            self.context = self.fd_months = self.residence = None
        self.active = request
        self.awaiting = False
        self.labels = ()
        self.asking = self.card = self.duration = self.target = None
        try:
            mark("control")
            decision = self.submit(request)
            mark("decision")
        except (TimeoutError, ConnectionError):
            self.uncertain = bool(request.action)
            return replace(
                self.offer("Cards" if request.action else "Customer Support"),
                reason="Service unavailable",
            )
        if not isinstance(decision, Decision):
            self.uncertain = bool(request.action)
            return replace(
                self.offer("Cards" if request.action else "Customer Support"),
                reason="Service unavailable",
            )
        code, f = decision.code, decision.fields
        if (
            code == "NOT_FOUND"
            and request.intent == "balance"
            and request.entities.last4
        ):
            return self.send(Request(intent="account_choices"))
        if code == "NOT_FOUND" and (
            request.entities.last4 or request.intent == "account_choices"
        ):
            return self.decline("owner")
        if code == "PUBLIC_ONLY":
            self.clear()
            return self.say(
                "handoff",
                "I can help with general questions. For your account details, please call from your registered mobile number, or I can connect you to support.",
                "मैं सामान्य सवालों में मदद कर सकती हूँ। अपने खाते की जानकारी के लिए कृपया अपने रजिस्टर्ड मोबाइल नंबर से कॉल करें, या मैं आपको सहायता टीम से जोड़ सकती हूँ।",
                "Main general sawaalon mein help kar sakti hoon. Account ki details ke liye apne registered mobile number se call karein, ya main aapko support se connect kar sakti hoon.",
                "General",
            )
        if code == "DENIED_UNVERIFIED":
            self.awaiting = True
            return self.say(
                "verify",
                "Verify on the secure keypad.",
                "सुरक्षित कीपैड पर सत्यापन करें।",
                "Secure keypad par verify kijiye.",
            )
        if code in ("CHOOSE_ACCOUNT", "CHOOSE_CARD"):
            labels = f.get("labels")
            if (
                not isinstance(labels, list)
                or not labels
                or not all(isinstance(x, str) and LABEL.fullmatch(x) for x in labels)
                or len(set(labels)) != len(labels)
            ):
                return self.offer("Customer Support")
            self.labels = tuple(labels)
            self.asking = "label"
            options = ", ".join(labels)
            if request.intent == "account_choices":
                self.active = Request(intent="balance")
                return self.say(
                    "clarify",
                    f"I couldn't match that ending. Which account ending, {options}?",
                    f"ये अंक नहीं मिले। किस खाते के अंतिम अंक, {options}?",
                    f"Ending match nahi hui. Kaunsi account ending, {options}?",
                )
            if request.intent == "salary_labels":
                self.active = Request(intent="balance")
                return self.say(
                    "clarify",
                    f"Salary accounts aren't marked. Which account ending, {options}?",
                    f"वेतन खाता चिह्नित नहीं है। कौन सा खाता, अंतिम अंक {options}?",
                    f"Salary account marked nahi hai. Kaunsi account ending, {options}?",
                )
            return self.say(
                "clarify",
                f"Which ending, {options}?",
                f"कौन से अंतिम अंक, {options}?",
                f"Kaunsi ending, {options}?",
            )
        if request.intent == "card_labels":
            mode, self.paused = self.paused, None
            label = f.get("last4")
            if (
                code != "OK"
                or not isinstance(label, str)
                or not LABEL.fullmatch(label)
                or request.entities.last4 not in (None, label)
            ):
                return self.offer("Cards")
            debit = request.entities.card_kind == "debit"
            if mode and debit:
                # A subsequent explicit selection still requires fresh confirmation.
                self.duration, self.target, self.card = mode, label, "unknown"
            card = "debit" if debit else "credit"
            hindi = "डेबिट" if debit else "क्रेडिट"
            return self.say(
                "cancelled",
                f"Block request cancelled. No block was applied. The {card} card ends in {label}.",
                f"ब्लॉक करने का अनुरोध रद्द हुआ। कार्ड ब्लॉक नहीं किया गया। {hindi} कार्ड के अंतिम अंक {label} हैं।",
                f"Block request cancel ho gayi. Card block nahi kiya. {card.title()} card ke last four digits {label} hain.",
            )
        if request.action:
            label = f.get("last4")
            if (
                code != "CONFIRM_REQUIRED"
                or f.get("action") != request.action
                or not isinstance(label, str)
                or not LABEL.fullmatch(label)
                or request.entities.last4 not in (None, label)
            ):
                self.uncertain = code == "CONFIRM_REQUIRED"
                return self.offer("Cards")
            self.pending = (request.action, label)
            if not request.action.endswith("_block"):
                return describe(self.language, request.action, label)
            question = block_question(
                self.language, request.action == "permanent_block"
            )
            return self.say(
                "confirm",
                f"{question} For card ending {label}, payments and ATM withdrawals will stop. Confirm on keypad.",
                f"{question} कार्ड {label} पर भुगतान और एटीएम निकासी बंद होंगे। कीपैड से पुष्टि करें।",
                f"{question} Card {label} par payments aur ATM withdrawals band honge. Keypad par confirm kijiye.",
            )
        from dialogue.personal import missing

        if code == "DATA_GAP" and (reply := missing(self.language, request.intent)):
            return reply
        from dialogue.history import response

        if result := response(self.language, request, decision):
            return result
        if code in ("OK", "PARTIAL") or (
            code == "DATA_GAP" and request.intent in {"cc_dates", "cc_bill_date"}
        ):
            from dialogue.holdings import formatted

            if result := formatted(self.language, request, decision):
                return result
            if (
                request.intent == "balance"
                and code == "OK"
                and re.fullmatch(r"[0-9]+(?:\.0+)?", str(f.get("balance")))
                and isinstance(f.get("last4"), str)
                and LABEL.fullmatch(f["last4"])
                and request.entities.last4 in (None, f["last4"])
            ):
                label = f["last4"]
                self.active = Request(intent="balance", entities=Entities(last4=label))
                from dialogue.personal_speech import number

                amount = number(f["balance"])
                return self.say(
                    "read",
                    f"Account ending {label} has ₹{amount}.",
                    f"खाते {label} में ₹{amount} हैं।",
                    f"Account {label} mein ₹{amount} hain.",
                )
            if request.intent in ("minimum", "benefits") and isinstance(
                f.get("account_type"), str
            ):
                variant = f["account_type"].lower()
                if variant not in {
                    "royale",
                    "digital",
                    "value",
                    "vikaas",
                    "bsbda",
                    "platinum",
                }:
                    return self.offer("Accounts")
                if request.intent == "benefits" and variant == "royale":
                    return answer("royale debit lounge", self.language)
                if request.intent == "benefits" and variant != "digital":
                    return self.offer("Accounts")
                return answer(request.intent + " account " + variant, self.language)
            if request.intent in ("fd_maturity", "due_first", "emi_due", "emi_funding"):
                key = {"fd_maturity": "fd_maturity", "due_first": "cc_due"}.get(
                    request.intent, "emi_due"
                )
                try:
                    value = date.fromisoformat(str(f.get(key)))
                except ValueError:
                    return self.offer("Customer Support")
                from dialogue.personal_speech import schedule

                text = schedule(self.language, key, value)
                return self.say(
                    "read",
                    text,
                    text,
                    text,
                    "Loans" if request.intent == "emi_funding" else None,
                )
        if request.intent.startswith("cc_") or request.intent in {
            "statement",
            "due_first",
        }:
            return self.offer("Cards")
        if request.intent.startswith("fd_"):
            return gap(self.language, "Deposits")
        return self.offer(
            {
                "inactive": "Accounts",
                "balance": "Accounts",
                "unclear_debit": "Payments",
                "due_first": "Cards",
                "salary_latest": "Accounts",
            }.get(
                request.intent,
                "Customer Support",
            )
        )

    def outcome(self, result: Decision):
        self.last_result = self._outcome(result)
        self.last_kind = self.last_result.kind
        return self.last_result

    def _outcome(self, result: Decision):
        """Only the trusted adapter may supply the matching confirmation response."""
        pending = self.pending
        self.clear()
        if pending and isinstance(result, Decision):
            action, label = pending
            if not action.endswith("_block"):
                key, value = (
                    ("block_state", "UNBLOCKED")
                    if action == "unblock"
                    else (action.split("_")[1], action.startswith("enable"))
                )
                if (
                    result.code == "APPLIED"
                    and result.fields == {"last4": label, "action": action, key: value}
                    and type(result.fields[key]) is type(value)
                ):
                    return describe(self.language, action, label, applied=True)
                return self.say(
                    "pending",
                    "I can't confirm the change.",
                    "बदलाव की पुष्टि नहीं है।",
                    "Change confirm nahi hua.",
                    "Cards",
                )
            state = "TEMPORARY" if action == "temporary_block" else "PERMANENT"
            if result.code == "APPLIED" and result.fields == {
                "last4": label,
                "action": action,
                "block_state": state,
            }:
                mode = state.lower()
                hindi = "अस्थायी" if state == "TEMPORARY" else "स्थायी"
                return self.say(
                    "applied",
                    f"Debit card {label} now has a {mode} block.",
                    f"डेबिट कार्ड {label} पर {hindi} रोक लग गई है।",
                    f"Debit card {label} par {mode} block lag gaya hai.",
                )
        return self.say(
            "pending",
            "I can't confirm the change.",
            "बदलाव की पुष्टि नहीं है।",
            "Change confirm nahi hua.",
            "Cards",
        )
