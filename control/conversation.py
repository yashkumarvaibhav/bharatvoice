"""Per-call SIMULATED request plan. The bank remains reachable only via Session.submit."""

import re
from dataclasses import replace

from app.contracts import Entities
from control import agenda
from control.capabilities import ACCOUNT_READS, account_slot, capability
from dialogue import public_terms
from dialogue.actions import NEG, UNSUPPORTED, channel_change
from dialogue.answers import Reply, say
from dialogue.holdings import intent
from dialogue.planner import ACTIONS, READS
from dialogue.probe import unique
from dialogue.questions import (
    ACTION,
    PRIVATE,
    URGENT,
    Question,
    outcomes,
    split,
    status,
    subject,
    topic,
)
from dialogue.refusals import forbidden
from dialogue.rewrite import private_query, product_terms
from dialogue.routing import (
    ACCOUNT_DATA,
    clarify,
    public_reference,
    public_scope,
    resolve_team,
)
from dialogue.session import Request, redact
from dialogue.teams import canonical_team, team

# "Give me" alone is a request for information. Require a person,
# a named team, or an explicit connection verb with a department.
PERSON = r"(?:someone|somebody|(?:(?:an?|the|real|live|human) )*(?:person|human|agent|executive|representative|advisor)|(?:the )?(?:[a-z]+ ){0,3}(?:team|department|support))"
HUMAN_REQUEST = re.compile(
    rf"\b(?:get me|give me|want|need|(?:talk|speak) (?:to|with)) {PERSON}\b"
    + rf"|\b(?:connect|transfer|put|get) me (?:through )?(?:to |with )(?:{PERSON}|(?:the )?(?:loans?|cards?|deposits?|accounts?|payments?|investments?|insurance|disputes|fraud))\b"
    + r"|\b(?:human agent|agent please|team se (?:baat|connect)|kisi se baat|insaan se baat)\b|विभाग से बात|प्रतिनिधि से|इंसान से बात|किसी से बात"
)


# This classification changes wording only. The closed capability and
# verification checks still own all reads and actions.
SERVICE_REQUEST = re.compile(
    r"\b(?:add(?:ing)?|remov(?:e|ing)|replac(?:e|ing)|updat(?:e|ing)|chang(?:e|ing)|"
    r"issu(?:e|ing)|dispatch|reschedule|renew|close|reset|activate|trace|reverse|"
    r"refund|track|resend|modify|register|cancel|request a|apply for|"
    r"kar do|karna hai|kar dijiye|badal\w*|judwa\w*|jod\w*)\b"
    r"|जोड़|जुड़वा|बदल|हटवा|हटाए|कर दो|कर दें|करना है|कर दीजिए|भेज दीजिए"
)
TRANSACTION_DETAIL = re.compile(
    r"\b(?:whose|recipient|beneficiary name|who received|sent|credited|transfer status|"
    r"payment status|pending|failed|utr|transaction id|kisko|kiske|bhej[ai]|gaya)\b"
    r"|किसके|किसको|भेजा|भेजी|पहुँच|पहुंच|जमा हुआ"
)
INFORMATION = re.compile(
    r"\b(?:what|which|when|how|who|where|why|does|do|is|are|can|will|"
    r"terms?|rules?|coverage|benefits?|offers?|discounts?|rates?|limits?|period|"
    r"kaise|kya|kaun|kab|kitn\w*|bata\w*)\b|क्या|कैसे|कौन|कब|कितन|छूट|बताइ|बताओ|नियम"
)


def information_only(caller, parts):
    """A public gap requires an entirely informational caller turn."""
    text = caller.casefold()
    if any(p.kind not in {"public", "not_in_kb"} for p in parts):
        return False
    if private_query(text) or any(
        pattern.search(text)
        for pattern in (
            PRIVATE,
            ACTION,
            URGENT,
            ACCOUNT_DATA,
            SERVICE_REQUEST,
            TRANSACTION_DETAIL,
        )
    ):
        return False
    return bool(public_scope(text) or INFORMATION.search(text))


def waiting(item, lang):
    """Closed, localised verification labels. No personal values."""
    fields = {
        "emi_due": ("EMI", "ईएमआई", "EMI"),
        "fd_summary": ("FD balance", "एफडी बैलेंस", "FD balance"),
        "balance": ("account balance", "खाते का बैलेंस", "account balance"),
        "cc_available": ("credit limit", "क्रेडिट सीमा", "credit limit"),
        "loan_outstanding": ("loan balance", "बकाया लोन", "loan balance"),
    }
    fields.update(
        {
            "emi_counts": ("loan EMIs", "लोन की किस्तें", "loan EMIs"),
            "emi_remaining": ("remaining EMIs", "बाकी किस्तें", "baaki EMIs"),
            "fd_rate": ("FD rate", "एफडी की दर", "FD rate"),
            "fd_maturity": ("FD maturity date", "एफडी की तारीख", "FD maturity date"),
            "account_type": ("account type", "खाते का प्रकार", "account type"),
            "cc_payment": (
                "credit card dues",
                "क्रेडिट कार्ड का बकाया",
                "credit card dues",
            ),
            "cc_dates": (
                "credit card dates",
                "बिल और भुगतान की तारीखों",
                "credit card dates",
            ),
            "statement": ("credit card bill", "क्रेडिट कार्ड का बिल", "credit card bill"),
            "cc_bill_date": ("card bill date", "बिल की तारीख", "bill date"),
            "due_first": ("card due date", "कार्ड की अंतिम तारीख", "card due date"),
            "transactions": ("transactions", "लेनदेन", "transactions"),
            "last_debit": ("latest debit", "आखिरी डेबिट", "latest debit"),
            "switches": ("card settings", "कार्ड की सेटिंग", "card settings"),
            "debit_status": ("debit card", "डेबिट कार्ड", "debit card"),
        }
    )
    if item.field in ACTIONS or ACTION.search(item.text):
        labels = ("debit card change", "डेबिट कार्ड में बदलाव", "debit card change")
    else:
        request = intent(item.text)
        labels = fields.get(item.field or (request.intent if request else ""))
    return labels[{"en": 0, "hi": 1, "hinglish": 2}[lang]] if labels else item.topic


class Conversation:
    @property
    def items(self):
        return self.state.items

    @items.setter
    def items(self, value):
        self.state.items = value

    def __init__(self, session):
        self.session = session
        self.state = session.public_history
        self.terms = public_terms.Context()
        self.holding = self.public_subject = self.last_read = ""
        self.slot = None
        self.account_label = None
        self.planned = False
        self.dispositions = []
        self.require_consent = False
        self.items = []
        self.expected = ()
        self.current = None
        self.remaining = []
        self.pending_reads = []
        self.clarifications = []
        self.unresolved = []
        self.choices = []
        self.direct = False
        self.transfer_source = None

    def reset(self):
        if self.items:
            # Retain only closed labels. Replacement and interruption never
            # resume a write or copy text, proof or a target into history.
            self.dispositions.append(
                agenda.snapshot(self.expected or self.distinct(), "superseded")
            )
        self.items = []
        self.expected = ()
        self.remaining = []
        self.pending_reads = []
        self.clarifications = []
        self.unresolved = []
        self.current = None
        self.direct = False
        self.transfer_source = None
        self.choices = []
        self.local_reads = {}

    def balance_target(self, q):
        """Resolve only the immediately preceding, completed savings read."""
        from dialogue.personal import balance_reference

        s = self.session
        if not (
            self.last_read == "balance"
            and self.account_label
            and s.active
            and s.active.intent == "balance"
            and s.active.entities.last4 == self.account_label
        ):
            return None
        return balance_reference(q)

    def balance_followup(self, target):
        s = self.session
        if target != "other":
            return Request(intent="balance", entities=Entities(slot=target))

        # Recheck ownership through policy, including when the previous read
        # named a slot directly and the caller never saw an account menu.
        choices = s.submit(Request(intent="account_choices"))
        labels = choices.fields.get("labels", [])
        if choices.code != "CHOOSE_ACCOUNT" or labels.count(self.account_label) != 1:
            return s.offer("Accounts")
        others = [label for label in labels if label != self.account_label]
        if not others:
            s.clear()
            return s.say(
                "read",
                "I couldn't find another savings account.",
                "मुझे कोई और बचत खाता नहीं मिला।",
                "Mujhe koi aur savings account nahi mila.",
            )
        # With multiple alternatives use the ordinary menu in its original
        # order, so “second” still denotes the second owned account.
        return Request(
            intent="balance",
            entities=Entities(last4=others[0] if len(others) == 1 else None),
        )

    def start(self, text, *, balance_target=None):
        s = self.session
        q = redact(text)
        previous_terms, self.terms = self.terms, public_terms.Context()
        if (
            self.planned
            and s.pending
            and self.current
            and self.current.field == "block"
            and re.fullmatch(
                r"(?:permanent(?:ly)?|स्थायी|hamesha)(?: block| कर दीजिए| please| instead| wala| ke liye|[.,! ])*",
                q,
            )
        ):
            cancelled = s.cancel()
            if cancelled.kind != "cancelled":
                return cancelled
            self.current.field = "permanent_block"
            return self.advance(
                s.send(Request(intent="debit_action", action="permanent_block"))
            )
        # Retain deferred writer gaps through clarification, even across a
        # verification event. A fresh topic supersedes the old public agenda.
        old_products = self.state.frame.get("products", [])
        held = self.state.held
        self.state.held = []
        self.reset()
        self.planned = False
        from dialogue.personal import (
            card_question,
            clarify_subject,
            dispute,
            loan_correction,
            lost_credit_block,
            personal_parts,
            personal_read,
            published,
            transfer_policy,
        )

        public = not (
            s.pending or s.awaiting or s.card or s.uncertain or URGENT.search(q)
        ) and published(q, self)

        if (
            not (s.uncertain or s.awaiting or s.pending or HUMAN_REQUEST.search(q))
            and forbidden(q) == "owner"
            and re.search("transfer|sent|भेज", q)
            and re.search("receiv|recipient|beneficiary|मिले", q)
        ):
            return s.offer("Payments")
        if (
            not public
            and not s.uncertain
            and not HUMAN_REQUEST.search(q)
            and (route := dispute(q))
        ):
            if s.pending or s.awaiting:
                stopped = s.cancel()
                if s.uncertain:
                    return stopped
            s.clear()
            queue, issue = route
            self.items = [
                Question(
                    1,
                    "",
                    False,
                    queue + " - " + issue,
                    outcome="offered",
                    team=canonical_team(queue),
                )
            ]
            self.unresolved = self.items.copy()
            return s.say(
                "handoff",
                "I can refer this transaction for investigation.",
                "मैं इस लेनदेन की जाँच का अनुरोध कर सकती हूँ।",
                "Main transaction ki jaanch ki request bhej sakti hoon.",
                queue,
            )

        if not s.uncertain and lost_credit_block(q):
            from dialogue.evidence import turn_language

            if s.pending or s.awaiting:
                stopped = s.cancel()
                if s.uncertain:
                    return stopped
            s.clear()
            s.language = turn_language(q, s.language, lost_credit=True)
            self.items = [
                Question(
                    1,
                    "",
                    True,
                    "Urgent: lost credit card, block requested",
                    team="Cards",
                )
            ]
            self.unresolved = self.items.copy()
            if self.require_consent:
                return self.transfer("Cards", [], {}, urgent=True)
            handoff = self.transfer("Cards", [], {})
            notice = s.say(
                "handoff",
                "I can't block a credit card on this call. I'm sending an urgent request to Cards now.",
                "मैं इस कॉल पर क्रेडिट कार्ड ब्लॉक नहीं कर सकती। मैं अभी Cards टीम को तत्काल मदद का अनुरोध भेज रही हूँ।",
                "Main is call par credit card block nahi kar sakti. Abhi Cards team ko urgent request bhej rahi hoon.",
            )
            return replace(handoff, text=notice.text)

        if (
            not public
            and not HUMAN_REQUEST.search(q)
            and (card_reply := card_question(s, q))
        ):
            self.items = [
                Question(1, "", True, "card controls", outcome=status(card_reply.kind))
            ]
            self.current = self.items[0]
            return card_reply
        mixed_parts = []
        if q and not (
            s.pending
            or s.awaiting
            or s.labels
            or s.card
            or s.uncertain
            or s.return_offered
            or HUMAN_REQUEST.search(q)
            or re.search(r"\b(?:english|hindi|hinglish)\b|हिंदी|अंग्रेजी", q)
        ):
            if not public and (corrected := loan_correction(q)):
                self.holding = "loan"
                self.last_read = ""
                self.slot = self.account_label = None
                s.clear()
                q = corrected
                if not re.search(
                    r"due|outstanding|balance|owe|amount|emi|instal+ment|किस्त|बकाया|बैलेंस",
                    q,
                ):
                    return clarify_subject(s, q)
            followup = (
                self.balance_followup(balance_target)
                if balance_target and not public
                else None
            )
            if isinstance(followup, Reply):
                self.items = [
                    Question(
                        1, "", True, "balance enquiry", outcome=status(followup.kind)
                    )
                ]
                return s.finish(followup)
            parts = [(q, followup)] if followup else personal_parts(q, self)
            if any(request is None for _, request in parts):
                mixed_parts, parts = parts, []
            elif not parts and (single := personal_read(q, self)):
                parts = [(q, single)]
            for n, (span, request) in enumerate(parts, 1):
                self.local_reads[n] = request
                self.items.append(
                    Question(n, span, True, topic(span), field=request.intent)
                )
        if (
            public
            and not s.product_model
            and transfer_policy(q)
            and not HUMAN_REQUEST.search(q)
        ):
            self.planned = True
            self.caller = q
            self.items = [
                Question(
                    1,
                    q,
                    False,
                    topic(q),
                    checked=Reply(
                        s.language, "handoff", "", "Payments", public_gap=True
                    ),
                )
            ]
        elif self.local_reads:
            self.planned = True
            self.caller = q
        elif s.product_model:
            from dialogue.cache_writer import public_only
            from dialogue.evidence import turn_language
            from dialogue.generation import propose

            explicit = HUMAN_REQUEST.search(q)
            mixed = None
            if (
                explicit
                and not forbidden(q)
                and not s.pending
                and not s.awaiting
                and not re.search(r"don't|do not|नहीं|mat ", q)
            ):
                prefix = q[: explicit.start()].strip(" .,?")
                if (
                    re.search(r"\b(and|then|also|aur)\b$|और$", prefix)
                    and len(prefix.split()) >= 3
                ):
                    mixed = q[explicit.start() :]
                    q = re.sub(r"(?:\b(?:and|then|also|aur)\b|और|[,.? ])+$", "", prefix)
            if (
                q
                and not forbidden(q)
                and not s.uncertain
                and HUMAN_REQUEST.search(q)
                and not re.search(r"don't|do not|नहीं|mat ", q)
            ):
                if s.pending or s.awaiting:
                    s.cancel()
                target = resolve_team(q, s.public_history, holding=self.holding)
                self.items = [Question(1, q, False, topic(q), team=target)]
                self.unresolved = self.items.copy()
                self.transfer_source = "human"
                return self.transfer(target, [], {})
            local = None
            focused = (
                not mixed_parts
                and not mixed
                and getattr(s.provider, "knowledge_mode", None) == "compact"
            )
            if focused and forbidden(q) == "owner":
                local = public_terms.possessive_markup(
                    q, turn_language(q, s.language), previous_terms, self.terms
                )
            protected = (
                not q
                or forbidden(q)
                and not (
                    forbidden(q) == "owner"
                    and (
                        product_terms(q)
                        or public_scope(q)
                        or public_reference(q, self.state.frame)
                        or local
                    )
                    and not re.search(
                        r"outstanding|dues?|actual balance|balance in|account balance|बकाया|बैलेंस बत",
                        q,
                    )
                    and not ACTION.search(q)
                )
                or URGENT.search(q)
                or s.pending
                or s.awaiting
                or s.labels
                or s.card
                or s.uncertain
                or s.asking
                or s.return_offered
                or ACTION.search(q)
                and re.search(NEG, q)
                or len(ACTION.findall(q)) > 1
                or re.search(
                    r"\b(human|agent|executive|english|hindi|hinglish|stop|cancel)\b|हिंदी|अंग्रेजी|रद्द",
                    re.sub(r"\bstop (?:earning )?savings interest\b", "", q)
                    if public_terms.trade_terms(q)
                    else q,
                )
            )
            can_plan = not protected and public_only(q, planning=True)
            if (
                not protected
                and not can_plan
                and len(split(q)) == 1
                and not re.search(r"\d|ending|last four|अंतिम अंक|आखिरी चार", q)
                and (read := capability(q, self.holding, self.last_read))
                in READS.values()
            ):
                # The redaction gate can withhold a word meaning both "last"
                # and "ending". Keep such unnumbered reads entirely local.
                self.planned = True
                self.caller = q
                s.language = turn_language(q, s.language)
                self.items = [Question(1, q, True, topic(q), field=read)]
            elif can_plan:
                s.language = turn_language(q, s.language)
                self.planned = True
                self.caller = q
                s.route = "writer"
                s.last_result = s.last_public = None
                from dialogue import budget
                from dialogue.generation import Part

                if focused and not local:
                    local = public_terms.resolve(
                        q, s.language, previous_terms, self.terms
                    )
                if local:
                    self.state.requests = {}
                    self.state.clear_legacy()
                    self.state.append((can_plan, local.text))
                    del self.state[:-8]
                    parts = [Part(q, "public", replace(local, queue=None))]
                    if local.queue:
                        parts.append(
                            Part(
                                q,
                                "public",
                                Reply(
                                    s.language,
                                    "handoff",
                                    "",
                                    local.queue,
                                    public_gap=True,
                                ),
                            )
                        )
                else:
                    try:
                        parts = propose(
                            s.provider,
                            q,
                            s.language,
                            s.previous_public or self.holding,
                            s.public_history,
                        )
                    except (budget.Limit, TimeoutError):
                        parts = [
                            Part(
                                q,
                                "public",
                                replace(
                                    clarify(s.language), reason="Service unavailable"
                                ),
                            )
                        ]
                requests = self.state.requests
                parts = self.review_plan(q, parts)
                public_terms.remember(previous_terms, self.terms, parts)
                s.previous_public = " ".join(
                    p.question for p in parts if p.kind == "public"
                )
                # Preserve the writer's public order even when its question paraphrases the caller.
                if any(p.reply is None for p in parts):
                    parts.sort(
                        key=lambda p: (
                            q.find(p.question.casefold())
                            if p.question.casefold() in q
                            else len(q)
                        )
                    )
                for n, part in enumerate(parts, 1):
                    self.items.append(
                        Question(
                            n,
                            part.question,
                            part.reply is None,
                            topic(part.question),
                            checked=part.reply,
                            field=part.field,
                            origin=part.origin,
                        )
                    )
                if mixed_parts:
                    # Keep the checked public answers. Neither the writer's order
                    # nor its field names can select a different personal read.
                    self.bind_mixed(mixed_parts)
                    requests = {}
                represented = {i.origin for i in self.items}
                for origin, (span, result) in requests.items():
                    if origin not in represented:
                        # Speech may have merged an exception or asked only the
                        # first clarification. Keep every original outcome.
                        self.items.append(
                            Question(
                                len(self.items) + 1,
                                span,
                                False,
                                topic(span),
                                result,
                                origin=origin,
                            )
                        )
                if mixed:
                    target = resolve_team(mixed, s.public_history, holding=self.holding)
                    self.items.append(
                        Question(
                            len(self.items) + 1,
                            mixed,
                            False,
                            topic(mixed),
                            checked=Reply(
                                s.language,
                                "handoff",
                                "",
                                target,
                                reason="Human requested",
                            ),
                        )
                    )
                if held and (
                    not self.state.frame.get("products")
                    or not old_products
                    or set(old_products).intersection(
                        self.state.frame.get("products", [])
                    )
                ):
                    for gap in held:
                        if not any(item.text == gap.text for item in self.items):
                            gap.origin = 0
                            gap.number = len(self.items) + 1
                            self.items.append(gap)
                if not self.items:
                    self.items = [
                        Question(
                            1, q, False, topic(q), checked=s.decline("unknown", team(q))
                        )
                    ]
            else:
                self.items = [
                    Question(
                        1,
                        q,
                        False,
                        "restricted enquiry"
                        if forbidden(q) or URGENT.search(q)
                        else topic(q),
                    )
                ]
        else:
            self.items = split(text)
        # Freeze the agenda before draining work. Never execute an inferred
        # omission, even when it looks like an action or a protected read.
        originals = self.distinct()
        absent = [] if self.local_reads else agenda.omissions(text, originals)
        if (
            absent
            and self.planned
            and len(originals) == 1
            and originals[0].checked
            and originals[0].checked.kind == "answer"
        ):
            # A single checked reply may cover several independent attributes.
            # Require separate rendered bindings, not merely a long writer span.
            from dialogue.bound import index, intent_attributes
            from kb.retrieve import canonical

            sample = s.provider.samples[-1] if s.provider.samples else {}
            attrs = {
                index()[0][b["row"]]["attribute"]
                for b in sample.get("bindings", [])
                if b["text"] in originals[0].checked.text
            }
            spans = split(text)
            if len(attrs) >= len(spans) and all(
                not part.private and intent_attributes(canonical(part.text)) & attrs
                for part in absent
            ):
                originals[0].parts = tuple(part.topic for part in spans)
                absent = []
        for missing in absent:
            missing.number = len(self.items) + 1
            missing.outcome = "failed"
            missing.failure = "unplanned_part"
            self.items.append(missing)
        self.expected = tuple(self.distinct())
        self.remaining = sorted(
            (i for i in self.items if i.outcome == "pending" or i in held),
            key=lambda i: (
                not (i.checked and i.checked.kind == "answer"),
                i.private,
                i.field in ACTIONS if self.planned else bool(ACTION.search(i.text)),
            ),
        )
        result = self.advance(original=text)
        if self.planned:
            s.parsed = None
            return s.finish(result)
        return result

    def bind_mixed(self, spans):
        public = [span for span, request in spans if request is None]
        private = [span for span, request in spans if request]
        checked = [
            item
            for item in self.items
            if item.checked
            and item.text.strip(" ?.।") not in private
            and (
                item.checked.kind == "answer"
                or any(item.text.strip(" ?.।") in span for span in public)
            )
        ]
        # A merged public answer can span several questions. Keep any
        # separately proposed gap for the same public team, even if the
        # writer supplied only a topic rather than the original wording.
        for item in self.items:
            if item in checked or not item.checked or item.checked.kind != "handoff":
                continue
            candidates = [
                span
                for span in public
                if team(span) == canonical_team(item.checked.queue)
            ]
            if candidates and item.text.strip(" ?.।") not in private:
                checked.append(
                    replace(item, text=candidates[-1], topic=topic(candidates[-1]))
                )
        for span in public:
            if not any(
                item.text.strip(" ?.।") in span or span in item.text for item in checked
            ):
                target = resolve_team(span, self.state)
                checked.append(
                    Question(
                        0,
                        span,
                        False,
                        topic(span),
                        checked=Reply(self.session.language, "handoff", "", target),
                    )
                )
        # Audit positions follow the caller. Only the execution queue
        # prioritises checked answers over verification.
        ordered = [(self.caller.find(i.text.strip(" ?.।")), i, None) for i in checked]
        for span, request in spans:
            if request:
                ordered.append(
                    (
                        self.caller.index(span),
                        Question(0, span, True, topic(span), field=request.intent),
                        request,
                    )
                )
        self.items = []
        for number, (_, item, request) in enumerate(
            sorted(ordered, key=lambda entry: entry[0]), 1
        ):
            item.number = number
            self.items.append(item)
            if request:
                self.local_reads[number] = request

    def review_plan(self, caller, parts):
        """Resolve gaps before sorting or queuing, including later keypad resumes."""
        from dialogue.cache_writer import CLAUSES
        from dialogue.generation import Part
        from dialogue.personal import transfer_policy

        if forbidden(caller):
            return parts
        clauses = [v.strip() for v in CLAUSES.split(caller) if v.strip()]
        reviewed = []
        general = information_only(caller, parts)
        spans = split(caller)
        if (
            len(spans) == 1
            and transfer_policy(caller)
            and not any(part.reply and part.reply.kind == "answer" for part in parts)
        ):
            return [
                Part(
                    caller,
                    "not_in_kb",
                    Reply(
                        self.session.language,
                        "handoff",
                        "",
                        "Payments",
                        public_gap=True,
                    ),
                    parts[0].origin if parts else 0,
                )
            ]
        if (
            len(parts) == 1
            and parts[0].reply
            and parts[0].reply.reason == "Service unavailable"
        ):
            # Keep the public planner for contextual and ambiguous questions.
            # On outage recover a single caller-supported operation before
            # splitting descriptions of the same balance or schedule.
            from dialogue.personal import published

            field = capability(caller, self.holding, self.last_read)
            if (
                field in READS.values()
                and (
                    len(spans) == 1
                    or field == "emi_due"
                    and all("emi" in i.text or "किस्त" in i.text for i in spans)
                )
                and (
                    not published(caller, self)
                    or field == "fd_rate"
                    and PRIVATE.search(caller)
                )
            ):
                return [Part(caller, "personal", None, field)]
            if len(spans) == 1 and field in ACTIONS:
                return [Part(caller, "action", None, field)]
            if (
                len(spans) == 1
                and self.last_read.startswith("emi_")
                and re.search("how many|kitni|कितनी", caller)
                and re.search("paid|remaining|left|भरी|बाकी|baaki", caller)
            ):
                return [Part(caller, "personal", None, "emi_counts")]

            # No usable plan. Classify each independent caller span locally.
            # A gap in a different clause must survive a successful read.
            parts = [replace(parts[0], question=s.text, origin=0) for s in spans]
        for part in parts:
            gap = part.kind == "not_in_kb"
            if not gap and not (part.reply and part.reply.kind == "clarify"):
                reviewed.append(part)
                continue
            # An invented paraphrase is never evidence for a read or change.
            span = part.question.casefold().strip(" ?।.")
            if len(clauses) == 1:
                span = caller
            elif span == caller.strip(" ?।.") and len(split(caller)) > 1:
                # A single writer gap for a mixed request cannot stand in
                # for a private read. Resolve the individual clauses below.
                span = ""
            elif not span or span not in caller:
                span = ""
            if (
                gap
                and span
                and (fact := public_terms.mutual_minimum(span, self.session.language))
            ):
                reviewed.append(Part(span, "public", fact, origin=part.origin))
                continue
            field = capability(span, self.holding, self.last_read) if span else None
            if field in READS.values() or field in ACTIONS:
                kind = "action" if field in ACTIONS else "personal"
                reviewed.append(Part(span, kind, None, field, part.origin))
            elif field == "clarify":
                reviewed.append(
                    Part(
                        span,
                        "public",
                        clarify(self.session.language),
                        origin=part.origin,
                    )
                )
            elif gap:
                target = resolve_team(
                    span or part.question, self.state, holding=self.holding
                )
                reviewed.append(
                    replace(
                        part,
                        reply=replace(
                            part.reply,
                            queue=target,
                            public_gap=general,
                        ),
                    )
                )
            else:
                reviewed.append(part)

        # A writer may omit the supported part altogether. Recover only caller
        # clauses, never allow an inferred change without the ordinary guard.
        for clause in clauses:
            field = capability(clause, self.holding, self.last_read)
            if not field or any(p.field == field for p in reviewed):
                continue
            if any(
                p.question.strip(" ?।.") == clause.strip(" ?।.") and p.kind == "public"
                for p in reviewed
            ):
                continue
            if field in READS.values() and (
                PRIVATE.search(clause)
                or self.holding
                and any(p.kind == "not_in_kb" for p in reviewed)
            ):
                reviewed.append(Part(clause, "personal", None, field))
            elif field in ACTIONS and any(p.kind == "not_in_kb" for p in reviewed):
                reviewed.append(Part(clause, "action", None, field))
        return reviewed

    def execute(self, item, original):
        """Use only closed context for references. Never give personal results to the writer."""
        s = self.session
        q = item.text
        if item.checked:
            from dialogue.table_speech import render_table

            return render_table(item.checked)
        if item.number in self.local_reads:
            return self.read(self.local_reads[item.number], q, item)
        if self.planned:
            if forbidden(self.caller) or forbidden(q):
                return s.decline("owner")
            if item.field in READS.values():
                # Bind account selection only to the caller, never a model entity.
                span = q if q in self.caller else self.caller
                slot = (
                    account_slot(span, self.slot)
                    if item.field in ACCOUNT_READS
                    else None
                )
                label = (
                    self.account_label
                    if item.field in ACCOUNT_READS and slot is None
                    else None
                )
                return self.read(
                    Request(
                        intent=item.field, entities=Entities(slot=slot, last4=label)
                    ),
                    q,
                    item,
                )
            if item.field in ACTIONS:
                return self.change(item)
            return clarify(s.language)
        if (
            forbidden(q)
            or not q
            or URGENT.search(q)
            or s.pending
            or s.awaiting
            or s.labels
            or s.card
            or s.uncertain
        ):
            return s.turn(original if original is not None else q)
        request = intent(q, self.holding, self.slot)
        if request and not re.search(
            r"\b(?:switch|hindi|english|hinglish|instead|actually|cancel|stop|wait|agent|human)\b|हिंदी|अंग्रेजी|रद्द|रुक",
            q,
        ):
            return self.read(request, q, item)
        if ACTION.search(q):
            if re.search(r"\bdebit\b|डेबिट", q):
                self.holding = "debit"
                # Only propose a reversible temporary block, never infer
                # permanent intent. A trusted keypad confirmation is mandatory.
                if re.search(r"\bblock\b|ब्लॉक|बंद कर", q) and not re.search(
                    r"permanent|स्थायी|temporary|temporar|credit|क्रेडिट|lost|खो|नहीं|मत |नही|\b(?:not|mat|nahi|never|don't|except|unblock|stop|cancel|disable|enable|pos|atm|ecom|both|other)\b|\d",
                    q,
                ):
                    return s.turn("temporarily block debit card")
            return s.turn(original if original is not None else q)
        if (
            not item.private
            and self.public_subject
            and not subject(q)
            and not PRIVATE.search(q)
            and re.search(
                r"\b(?:it|that|minimum|maximum|amount|apply|online|renewal|redeem|currency|currencies|pounds|dollars|interest|tenure|rate|nominee|fees?)\b|उसमें|उसका|ब्याज|अवधि",
                q,
            )
        ):
            q = self.public_subject + " " + q
            item.text = q
            item.topic = topic(q)
        if (
            self.public_subject == "fd overdraft"
            and subject(q) == "fd"
            and re.search(r"\b(that|this|it|uska)\b", q)
        ):
            q = "overdraft " + q
        if not item.private and subject(q):
            self.public_subject = subject(q)
        return s.turn(
            q
            if q != item.text or original is None or q != redact(original)
            else original
        )

    def change(self, item):
        """Validate the action against caller words before preparing any binding."""
        q, s = self.caller, self.session
        if re.search(NEG + "|" + UNSUPPORTED, q) or forbidden(q):
            return clarify(s.language)
        change = channel_change(q, None)
        if change and change[0] == item.field:
            action = item.field
        elif re.search(r"\bunblock\b", q) and item.field == "unblock":
            action = "unblock"
        elif re.search(r"\b(?:block|freeze)\b|ब्लॉक|बंद कर", q) and item.field in {
            "block",
            "temporary_block",
            "permanent_block",
        }:
            if not re.search(r"debit|डेबिट", q) and self.holding != "debit":
                return s.block(q, None)
            permanent = re.search("permanent|(?<!अ)स्थायी|hamesha", q)
            temporary = re.search("temporar|अस्थायी|कुछ समय", q)
            if permanent and temporary:
                return clarify(s.language)
            action = "permanent_block" if permanent else "temporary_block"
            if not permanent and not temporary:
                item.field = "block"
            else:
                item.field = action
        else:
            return clarify(s.language)
        self.holding = "debit"
        self.last_read = ""
        return s.send(Request(intent="debit_action", action=action))

    def read(self, request, q, item):
        s = self.session
        if request.intent in {"transactions", "last_debit"} and not self.local_reads:
            # A planner supplies a field, never the user's transaction filters.
            from dialogue.history import lookup

            span = self.caller if self.planned and q not in self.caller else q
            e = request.entities
            span = span.replace("_", " ")
            bound = lookup(span, s.today, e.slot, e.last4)
            if bound:
                request = bound
            elif (
                self.last_read in {"transactions", "last_debit"}
                and s.active
                and s.active.intent == self.last_read
                and re.search(
                    r"repeat|again|dobara|phir|दोहरा|फिर से|debit.*credit|credit.*debit",
                    span,
                )
            ):
                request = s.active
            elif request.intent == "transactions" and re.fullmatch(
                r"(?:the )?(?:last|latest|most recent) one[?. ]*", span
            ):
                request = Request(
                    intent="transactions",
                    entities=Entities(slot=e.slot, last4=e.last4, latest=True),
                )
            elif not (
                request.intent == self.last_read == "last_debit"
                and account_slot(span, None)
                and not re.search(
                    r"\d|credit|payment|paid|merchant|shop|दुकान|भुगतान", span
                )
            ):
                request = Request(intent="history_details")
        s.timed_out = False
        s.parsed = None
        s.last_result = None
        item.private = True
        self.remember(request)
        if request.intent == "switches":
            from dialogue.personal import selection

            narrow = selection(
                self.caller if self.planned and not self.local_reads else q, "debit"
            )
            if narrow and narrow.intent == "switches":
                request = request.model_copy(
                    update={
                        "entities": request.entities.model_copy(
                            update={"channels": narrow.entities.channels}
                        )
                    }
                )
        if self.planned:
            return s.send(request)
        s.planned_read = request
        try:
            return s.turn(q)
        finally:
            s.planned_read = None

    def remember(self, request):
        self.last_read = request.intent
        if request.intent.startswith("fd_"):
            self.holding = "fd"
        elif request.intent.startswith("cc_") or request.intent in {
            "statement",
            "due_first",
        }:
            self.holding = "credit"
        elif request.intent in {"switches", "debit_status", "pos_status"}:
            self.holding = "debit"
        elif request.intent in {
            "account_type",
            "account_opened",
            "balance",
            "transactions",
            "large_transactions",
            "last_debit",
        }:
            self.holding = "saving"
            self.slot = request.entities.slot
            self.account_label = request.entities.last4
        elif request.intent.startswith(("emi_", "loan_")) or request.intent in {
            "closure_quote",
            "foreclosure",
        }:
            self.holding = "loan"
        else:
            self.holding = ""

    def resume_verified(self, words=None):
        """The queue belongs to this call, independent of the transient session cursor."""
        # The verifier has already accepted the keypad event. Its separate
        # caller text may amend a read, never supply proof or confirm a write.
        from dialogue.personal import loan_correction, personal_read
        from dialogue.session import CORRECT, STOP

        s = self.session
        q = redact(words) if words else ""
        if words and (not q or forbidden(q) or STOP.search(q) or URGENT.search(q)):
            self.reset()
            return s.cancel()
        if CORRECT.search(q) or re.search(r"\bnot\b|नहीं|नही |nahi\b", q):
            replacement = personal_read(loan_correction(q) or q, self)
            if (
                not self.pending_reads
                or not s.awaiting
                or not replacement
                or replacement.action
                or ACTION.search(q)
                or HUMAN_REQUEST.search(q)
            ):
                self.reset()
                stopped = s.cancel()
                return clarify(s.language) if stopped.kind == "cancelled" else stopped
            item, _ = self.pending_reads[0]
            item.text, item.topic, item.field = "", topic(q), replacement.intent
            self.pending_reads[0] = (item, replacement)
            self.local_reads[item.number] = replacement
            self.remember(replacement)
        if self.pending_reads:
            (self.current, request), *tail = self.pending_reads
            self.pending_reads = []
            self.remaining = [item for item, _ in tail]
            return self.advance(self.session.send(request))
        reply = self.session.resume()
        return self.advance(reply) if self.current else reply

    def advance(self, resume=None, original=None):
        """Drain public, then protected work. Only a keypad or clarification pauses it."""
        s = self.session
        lines = []
        sources = {}
        last = resume
        private = False
        self.direct = False
        self.transfer_source = None
        while resume or self.remaining:
            if resume:
                reply, resume = resume, None
            else:
                self.current = self.remaining.pop(0)
                before = len(s.provider.samples) if s.product_model else 0
                reply = self.execute(
                    self.current, original if len(self.items) == 1 else None
                )
                if (
                    s.product_model
                    and not self.planned
                    and reply.kind == "handoff"
                    and any(
                        reply.queue in d.get("writer_gaps", [])
                        for d in s.provider.samples[before:]
                    )
                ):
                    # A protected fallback cannot authorize a direct transfer.
                    # Leave it as an offer unless the normal review ran.
                    reply = replace(
                        reply,
                        queue=resolve_team(
                            self.current.text, self.state, holding=self.holding
                        ),
                    )
            item = self.current
            if (
                reply.kind == "read"
                and s.active
                and s.active.intent in ACCOUNT_READS | {"large_transactions"}
                and s.active.entities.last4
            ):
                # Resolve a keypad-era account choice locally. Never put a
                # last-four label in the public history or a writer request.
                self.account_label = s.active.entities.last4
                self.last_read = s.active.intent
                self.holding = "saving"
            last = reply
            item.outcome = (
                "failed"
                if reply.reason == "Service unavailable"
                else status(reply.kind)
            )
            if not self.planned and item.topic != "restricted enquiry":
                item.parts = tuple(outcomes(item.text, reply.kind))
            sources.update({p["id"]: p for p in reply.citations})
            private |= reply.kind == "read"
            if reply.queue:
                item.team = canonical_team(reply.queue)
                if item.team == "General" and not reply.reason:
                    item.team = team(item.text)
                if reply.kind == "handoff":
                    self.unresolved.append(item)
                    if s.product_model:
                        item.outcome = "offered"
                    if (
                        len(self.items) == 1
                        and not item.checked
                        and (
                            not self.planned
                            or self.local_reads
                            # Keep Session's PUBLIC_ONLY instructions when a
                            # writer-routed personal request cannot be served.
                            or (item.private and reply.queue == "General")
                        )
                    ):
                        return reply
                    continue
            if reply.kind == "verify" and s.awaiting and s.active:
                # A public gap is still queued after the read. Acknowledge
                # it now so verification never sounds like a prerequisite.
                for gap in self.unresolved:
                    if (
                        gap.checked
                        and not gap.checked.reason
                        and not PRIVATE.search(gap.text)
                    ):
                        lines.append(
                            public_terms.gap_notice(gap.text, s.language)
                            or {
                                "en": "I can’t confirm that part from the published terms.",
                                "hi": "प्रकाशित शर्तों से मैं इस हिस्से की पुष्टि नहीं कर सकती।",
                                "hinglish": "Published terms se main yeh hissa confirm nahi kar sakti.",
                            }[s.language]
                        )
                self.pending_reads = [
                    (item, s.active),
                    *((other, None) for other in self.remaining),
                ]
                self.remaining = []
                for other, _ in self.pending_reads:
                    other.outcome = "verify"
                topics = ", ".join(
                    dict.fromkeys(waiting(i, s.language) for i, _ in self.pending_reads)
                )
                reply = s.say(
                    "verify",
                    f"Sure, to help with your {topics}, I need to verify you first. Please enter your code on the secure keypad.",
                    f"आपके {topics} के लिए पहले पहचान की पुष्टि कर लूँ। कृपया सुरक्षित कीपैड पर अपना कोड डालें।",
                    f"Aapke {topics} ke liye pehle aapko verify karna hoga. Please secure keypad par apna code daaliye.",
                )
                if (
                    self.planned
                    and s.public_history
                    and s.public_history[-1][0] == self.caller
                ):
                    caller, public = s.public_history[-1]
                    s.public_history[-1] = (caller, unique([public, reply.text]))
            if (
                reply.kind == "confirm"
                and self.planned
                and s.pending
                and s.pending[0].endswith("_block")
            ):
                action, label = s.pending
                permanent = action == "permanent_block"
                duration = "permanently" if permanent else "temporarily"
                hindi = "स्थायी" if permanent else "अस्थायी"
                mix = "permanent" if permanent else "temporary"
                reply = s.say(
                    "confirm",
                    f"Shall I {duration} block your debit card ending in {label}? Payments and ATM withdrawals will stop. Please confirm on the keypad.",
                    f"क्या मैं {label} पर समाप्त होने वाले आपके डेबिट कार्ड पर {hindi} रोक लगा दूँ? भुगतान और एटीएम निकासी बंद हो जाएँगे। कृपया कीपैड पर पुष्टि करें।",
                    f"Kya main {label} wale debit card par {mix} block laga doon? Payments aur ATM withdrawals band ho jayenge. Please keypad par confirm kijiye.",
                )
            if reply.kind == "confirm" and item.field == "block":
                alternative = {
                    "en": "If you want a permanent block instead, say so before confirming.",
                    "hi": "अगर स्थायी रोक चाहिए तो पुष्टि से पहले बताइए।",
                    "hinglish": "Permanent block chahiye toh confirm karne se pehle bataiye.",
                }[s.language]
                reply = replace(reply, text=reply.text + " " + alternative)
            if reply.kind == "clarify" and item.checked:
                self.clarifications.append(reply)
                continue
            lines.append(reply.text)
            if (
                reply.kind in {"verify", "confirm"}
                or reply.kind == "clarify"
                and not item.checked
            ):
                return replace(
                    reply, text=unique(lines), citations=tuple(sources.values())
                )
            if reply.kind == "clarify":
                self.clarifications.append(reply)
        if self.clarifications:
            self.state.held = self.unresolved.copy()
            prompt = self.clarifications[0]
            return replace(
                prompt,
                # Keep a completed read on the protected speech path even
                # when the writer also failed to resolve a separate clause.
                kind="read"
                if private
                and not self.unresolved
                and prompt.reason == "Service unavailable"
                else prompt.kind,
                text=unique([*lines, prompt.text]),
                citations=tuple(sources.values()),
            )
        if self.unresolved:
            self.choices = list(dict.fromkeys(i.team for i in self.unresolved))
            if len(self.choices) > 1:
                return self.choice(lines, sources)
            target = self.choices.pop()
            if self.planned and all(i.checked for i in self.unresolved):
                self.transfer_source = (
                    "human"
                    if any(
                        i.checked.reason == "Human requested" for i in self.unresolved
                    )
                    else "writer"
                )
                return self.transfer(target, lines, sources)
            topics = ", ".join(dict.fromkeys(i.topic for i in self.unresolved))
            gap = say(
                s.language,
                "handoff",
                f"I can't confirm that part ({topics}).",
                f"मैं इस हिस्से की पुष्टि नहीं कर सकती ({topics})।",
                f"Main yeh hissa confirm nahi kar sakti ({topics}).",
                target,
            )
            return replace(
                gap, text=unique([*lines, gap.text]), citations=tuple(sources.values())
            )
        if not last:
            return s.offer("General")
        # Distinct postings can have identical display fields. Never
        # deduplicate sentences in a verified statement.
        if (
            len(lines) == 1
            and last.kind == "read"
            and s.active
            and (s.active.entities.above is not None or s.active.entities.count)
        ):
            return last
        return replace(
            last,
            kind="clarify" if self.clarifications else "read" if private else last.kind,
            text=unique(lines) or s.offer("General").text,
            citations=tuple(sources.values()),
        )

    def choice(self, lines, sources):
        options = ", ".join(self.choices)
        lang = self.session.language
        prompt = {
            "en": f"Which team should I connect you to for the remaining questions, {options}?",
            "hi": f"बाकी सवालों के लिए किस टीम से जोड़ूँ, {options}?",
            "hinglish": f"Baaki sawaalon ke liye kis team se jodun, {options}?",
        }[lang]
        for i in self.unresolved:
            i.outcome = "clarify"
        return Reply(
            lang,
            "clarify",
            unique([*lines, prompt]),
            citations=tuple(sources.values()),
        )

    def choose(self, text):
        self.transfer_source = "choice"
        q = redact(text)
        if not q or forbidden(q):
            return self.start(text)
        if team(q) in self.choices and not re.search(r"[?？]", q):
            return self.transfer(team(q), [], {})
        if re.search(
            r"[?？]|\b(what|how|when|why|where|which|can|tell|is|does|kya|kitna|kaise|fees?|rates?|balance|tenure|minimum|charges?|interest|limits?|batao)\b|क्या|कितन|कैसे|शुल्क|ब्याज|सीमा|बताइ",
            q,
        ):
            self.state.held = self.unresolved.copy()
            return self.start(text)
        matches = [
            name for name in self.choices if name.lower() in q or team(q) == name
        ]
        if len(matches) != 1:
            from kb.retrieve import terms

            overlaps = [
                (len(terms(q) & terms(i.text)), i.team) for i in self.unresolved
            ]
            best = max(n for n, _ in overlaps)
            candidates = {name for n, name in overlaps if n == best and n}
            if len(candidates) == 1:
                return self.transfer(candidates.pop(), [], {})
            if re.fullmatch(
                r"(?:any(?:one| team)?|general|kisi se bhi|कोई भी|any of them)[.!। ]*",
                q,
            ):
                return self.transfer("General", [], {})
            return self.choice([], {})
        return self.transfer(matches[0], [], {})

    def transfer(self, target, lines, sources, *, urgent=False):
        # A writer gap, an inferred team and a lost-card report are never
        # consent. Keep this policy across verification and clarification.
        self.direct = not self.require_consent
        self.choices = []
        topics = list(
            dict.fromkeys(i.topic for i in self.unresolved if i.team == target)
        )
        reason = ", ".join(topics) or "banking enquiry"
        public_gap = (
            bool(self.unresolved)
            and not any(i.private or i.field for i in self.items)
            and all(
                not i.private and i.checked and i.checked.public_gap
                for i in self.unresolved
            )
        )
        if self.require_consent:
            message = {
                "en": f"Would you like me to connect you to {target}?",
                "hi": f"क्या मैं आपकी बात {target} की टीम से करवाऊँ?",
                "hinglish": f"Kya main aapko {target} team se connect karoon?",
            }
            if urgent:
                lines.append(
                    {
                        "en": "I can't block a credit card on this call. This needs urgent help.",
                        "hi": "मैं इस कॉल पर क्रेडिट कार्ड ब्लॉक नहीं कर सकती। तुरंत मदद ज़रूरी है।",
                        "hinglish": "Main is call par credit card block nahi kar sakti. Urgent help chahiye.",
                    }[self.session.language]
                )
            elif public_gap:
                lines.append(
                    {
                        "en": "I couldn't verify that detail.",
                        "hi": "मैं इसकी पुष्टि नहीं कर सकती।",
                        "hinglish": "Main iski pushti nahi kar sakti.",
                    }[self.session.language]
                )
        elif public_gap:
            message = {
                "en": f"I don't have that detail in the information I can check here. I'll pass your question to a specialist in {target}.",
                "hi": f"यहाँ मैं जो जानकारी देख सकती हूँ, उसमें मुझे यह बात नहीं मिली। मैं आपका सवाल {target} के विशेषज्ञ को भेजती हूँ।",
                "hinglish": f"Yahaan main jo information check kar sakti hoon, usmein mujhe yeh detail nahi mili. Main aapka sawaal {target} ke specialist ko bhejti hoon.",
            }
        else:
            message = {
                "en": f"I’ll connect you to {target} for {reason}.",
                "hi": f"{reason} के लिए आपको {target} से जोड़ती हूँ।",
                "hinglish": f"{reason} ke liye aapko {target} se jodti hoon.",
            }
        lines.append(message[self.session.language])
        for item in self.unresolved:
            # All unresolved topics are in the durable summary. Preserve
            # each topic's specialist separately from the recipient.
            item.specialist = item.team
            item.outcome = "offered" if self.require_consent else "transfer_pending"
            item.team = target
        return Reply(
            self.session.language,
            "handoff",
            unique(lines),
            target,
            tuple(sources.values()),
            public_gap=public_gap,
        )

    def distinct(self):
        # A partial answer and a gap for the same proposed request share one
        # outcome. The outstanding work takes precedence over partial success.
        groups = {}
        for item in self.items:
            groups[item.origin or -item.number] = item
        return list(groups.values())

    def events(self, phase):
        return agenda.snapshot(self.expected or self.distinct(), phase)

    def summary(self):
        return [f"{item.number}. {item.topic}" for item in self.unresolved]
