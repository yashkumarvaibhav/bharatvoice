"""Split independent requests without breaking comparisons or action safeguards."""

import re
from dataclasses import dataclass
from functools import cache

from dialogue.answers import Reply
from dialogue.conditions import CARDS, SAVINGS
from dialogue.refusals import forbidden
from dialogue.rewrite import existing_read, private_query
from dialogue.session import redact
from kb.retrieve import canonical, terms

PRIVATE = re.compile(
    r"\b(?:my|mine|mera|meri|mere|our|apna|apni|apne|we have|did i|i have|myself|ending|last four)\b|मेर[ेीा]|अपन[ेाी]|आखिरी|अंतिम अंक"
)
ACTION = re.compile(
    r"\b(?:enable|disable|block|unblock|freeze|unfreeze|turn off|turn on|switch on|switch off|lost|stolen|cancel|band kar(?:o|na|iye)?|chalu kar(?:o|na|iye)?)\b|ब्लॉक|रोक दो|बंद कर|चालू कर|खो गया|रद्द"
)
URGENT = re.compile(
    r"fraud|unauthori[sz]ed|unrecogni[sz]ed|didn.t make|did not make|nahi kiya|नहीं किया|धोखा|ठगी"
)


@dataclass
class Question:
    number: int
    text: str
    private: bool
    topic: str
    outcome: str = "pending"
    team: str | None = None
    parts: tuple[str, ...] = ()
    checked: Reply | None = None
    field: str = ""
    failure: str = ""
    origin: int = 0
    specialist: str | None = None

    @property
    def state(self):
        # The older wire vocabulary remains available to dashboard consumers.
        return {
            "verify": "waiting_verification",
            "confirm": "waiting_confirmation",
            "answer": "answered",
            "transfer": "transferred",
            "offered": "pending",
        }.get(self.outcome, self.outcome)

    def event(self):
        return {
            "number": self.number,
            "topic": self.topic,
            "outcome": self.outcome,
            "state": self.state,
            "team": self.team,
            **({"specialist": self.specialist} if self.specialist else {}),
        }


def topic(q):
    """Closed summary labels only. Never persist caller text or identifiers."""
    keys = terms(q)
    labels = (
        "fraud",
        "dispute",
        "locker",
        "insurance",
        "mutual",
        "demat",
        "upi",
        "neft",
        "rtgs",
        "imps",
        "emi",
        "loan",
        "fd",
        "rd",
        "deposit",
        "card",
        "balance",
        "saving",
        "account",
        "passbook",
        "transaction",
        "payment",
    )
    if "पासबुक" in keys:
        keys.add("passbook")
    if "बीमा" in keys or "health" in keys:
        keys.add("insurance")
    if "sip" in keys:
        keys.add("mutual")
    name = next((k for k in labels if k in keys), "general")
    features = (
        "foreclosure",
        "processing",
        "replacement",
        "markup",
        "penalty",
        "discount",
        "charge",
        "fee",
        "limit",
        "interest",
        "rate",
        "maturity",
        "balance",
        "due",
        "status",
        "document",
        "eligibility",
        "payment",
        "transfer",
        "amount",
        "tenure",
        "reward",
        "refund",
    )
    feature = next((k for k in features if k in keys and k != name), "enquiry")
    for clue, label in (
        (r"cooling|cool[ -]off|कूलिंग|रोक", "cooling period"),
        (r"nominee|नामांक", "nominee"),
        (r"pause|suspend|रोक", "pause period"),
        (r"cutoff|deadline|time limit", "delivery deadline"),
        (r"delivery|courier|कूरियर", "delivery charges"),
        (r"reschedule|shift|moving|change|बदल", "change request"),
        (r"payout|proceeds", "maturity proceeds"),
        (r"eligib|qualif|staff|employee|छूट", "eligibility"),
        (r"opening date|खोलने की", "opening date"),
        (r"lost|lock |चाबी|चाबि|खो जाए", "replacement"),
        (r"reward|points|पॉइंट", "reward terms"),
        (r"lounge|लाउंज", "lounge access"),
        (r"insurance|ambulance|बीमा", "coverage"),
        (r"visit|quota", "visit quota"),
        (r"फँस|retained|stuck", "retained card"),
        (r"penalty|जुर्माना", "penalty"),
    ):
        if re.search(clue, q):
            feature = label
            break
    return name + " " + feature


DEDUCTION = re.compile(
    r"\b(?:deducted|charged|debited|kata|kate|kati|katauti)\b|"
    r"(?:कट[ाीे]|काट[ाीे]|कटौती)(?![\wऀ-ॿ])"
)
HYPOTHETICAL = re.compile(
    r"\b(?:if i|suppose|hypothetically|agar|would be|will be|kateg[ai]|katenge)\b|"
    r"अगर|यदि|कटेग|कटेंग|जाएग|जायेग"
)


def recorded_charge(q):
    """Require an owned event or holding, independent of the deduction verb."""
    q = q.casefold()
    if HYPOTHETICAL.search(q):
        return False
    if re.search(
        r"\b(?:i (?:sent|transferred|was charged)|was i charged|charged me|"
        r"maine .*?(?:bhej[ai]|bheje|kiya))\b|मैंने .*?(?:भेज[ाीे]|किया)(?![\wऀ-ॿ])",
        q,
    ):
        return True
    owned = PRIVATE.search(q) or re.search(
        r"\b(?:yesterday|kal|last night|last week|mujhse)\b|कल |मुझसे", q
    )
    if not owned:
        return False
    if DEDUCTION.search(q):
        return True
    return bool(
        re.search(
            r"\b(?:neft|imps|rtgs|transfer|payment|transaction)\b|भुगतान|लेनदेन",
            canonical(q),
        )
        and re.search(
            r"\b(?:where|whose|recipient|beneficiary|went|reach|yesterday|did i pay|did i send|did it cost|kahan|kisko)\b|कहाँ|किसे|किसके",
            q,
        )
        or PRIVATE.search(q)
        and re.search(r"\b(?:penalty|penalties)\b|जुर्माना|पेनल्टी", q)
        and not re.search(
            r"\b(?:general|published|policy|rules?|will|would)\b|नियम|सामान्य", q
        )
    )


def personal(q):
    if recorded_charge(q):
        return True
    if (
        ACTION.search(q)
        or PRIVATE.search(q)
        and (terms(q) & {"emi", "saving", "fd", "loan"})
    ):
        return True
    # The legacy private router also recognises bare past-tense verbs.
    # Keep all other evidence, including ownership and action safeguards.
    if not PRIVATE.search(q):
        q = re.sub(r"कटे(?:ं)?ग[ाीे]", " ", DEDUCTION.sub(" ", q))
    if existing_read(q):
        return True
    return bool(
        private_query(q)
        or PRIVATE.search(q)
        and re.search(
            r"balance|outstanding|limit|dues?|matur|amount|statement|transaction|paid|left|status|loan|emi|बैलेंस|बकाया|राशि|खाते में|लोन|किस्त|कार्ड|कटे|कटा",
            q,
        )
        and not re.search(r"minimum|eligibility|apply|if i|khol|खोल|न्यूनतम", q)
    )


def domain(q):
    keys = terms(q)
    if keys & {
        "insurance",
        "health",
        "policy",
        "sip",
        "mutual",
        "demat",
        "fund",
        "investment",
    }:
        return "investment"
    if keys & {"dispute", "fraud"}:
        return "dispute"
    if keys & {"locker", "passbook", "पासबुक"}:
        return "locker"
    if keys & {"upi", "neft", "imps", "rtgs", "cheque"}:
        return "payment"
    if keys & {"card", "credit", "debit", "atm", "pos", "ecom"} or keys & CARDS:
        return "card"
    if "rd" in keys:
        return "deposit"
    if keys & {"loan", "emi", "instalment"}:
        return "loan"
    if keys & {"fd", "rd", "fcnr", "deposit"}:
        return "deposit"
    if keys & ({"saving", "balance", "account"} | SAVINGS):
        return "account"
    return ""


@cache
def compound_names():
    """An 'and' inside a published product name is not a clause boundary."""
    from kb.rate_table import publication

    names = {
        r[k].casefold()
        for r in publication()["rows"]
        for k in ("product", "variant")
        if "&" in r[k]
    }
    return tuple(re.sub(r"\s*&\s*", " and ", name) for name in names)


def public_detail(text):
    """A named product and a policy attribute can stand without a question verb."""
    return bool(
        domain(text)
        and re.search(
            r"\b(?:minimum|maximum|limit|fees?|charges?|tenure|rate|collateral|discount|eligibility|investment|instalment|wait|age|duration|benefits?|waiver)\b|शुल्क|न्यूनतम|अधिकतम|अवधि|छूट|इंतज़ार|इंतजार|पात्रता|ब्याज",
            canonical(text),
        )
    )


def declined_lookup(text):
    """A standalone instruction declining a lookup is not another request."""
    q = text.casefold().strip(" .,?।!")
    return bool(
        PRIVATE.search(q)
        and not ACTION.search(q)
        and not public_detail(q)
        and re.search(
            r"\b(?:do not|don['’]t|never) (?:check|access|look up|fetch|open|pull|read)\b|"
            r"\b(?:check|dekh\w*|dekho|kh[o]+l\w*) (?:mat|nahi[n]?)\b|"
            r"\bmat (?:check|dekh\w*|khol\w*)\b|"
            r"(?:जां?च|जाँच|चेक|देख\S*|खोल\S*) (?:मत|नहीं)|(?:मत|नहीं) (?:देख|खोल|चेक|जाँच|जांच)",
            q,
        )
    )


def assumption(text):
    """A stated hypothetical condition modifies the request it accompanies."""
    q = text.casefold().strip(" .,?।!")
    return bool(
        re.match(
            r"(?:assum(?:e|ing)|suppose|say that|maan (?:lo|lijiye|le)|man lo)\b|मान (?:लो|लीजिए|लीजिये|लें)|मानकर",
            q,
        )
        and not ACTION.search(q)
        and not re.search(
            r"\b(?:how|what|which|when|why|tell|check|show|kitn\w*|kya|bata\w*)\b|कितन|क्या|बताइ|बताओ|कौन|कब",
            q,
        )
    )


def account_context(text):
    """A stated account type can qualify a subsequent public tariff."""
    q = canonical(text)
    return bool(
        re.search(r"\b(?:i have|i hold|my|mera|mere|meri)\b|मेर[ेीा]", q)
        and re.search(r"\b(?:account|khaat[ae]|khat[ae])\b", q)
        and not (ACTION.search(text) or existing_read(text) or public_detail(text))
        and not re.search(
            r"\b(?:when|how|what|which|check|balance|status|transaction|statement|kitn\w*|kya)\b|क्या|कितन|बताइ",
            q,
        )
    )


def split(raw):
    q = redact(raw)
    if not q or forbidden(q) or URGENT.search(q):
        return [Question(1, q, False, "restricted enquiry")]
    if re.search(r"\b(?:not|except|instead|mat|nahi)\b|नहीं|मत ", q) and ACTION.search(
        q
    ):
        return [Question(1, q, True, topic(q))]
    segmented = q
    if " and " in q and not ACTION.search(q):
        for name in compound_names():
            segmented = segmented.replace(name, name.replace(" and ", " & "))
    pieces = re.split(
        r"(?:[?？;।]+|(?<!\d)\.(?=\s)|,(?!\d)|\b(?:and then|and also|also|and|then|aur|phir)\b|और|फिर)",
        segmented,
    )
    requested = [v for v in pieces if not declined_lookup(v)]
    if any(v.strip() for v in requested) and len(requested) < len(pieces):
        pieces = requested
        q = " and ".join(v.strip() for v in requested if v.strip())
    parts = []
    for piece in pieces:
        fragment = piece.strip(" ,।?!")
        if not fragment:
            continue
        if not parts:
            parts.append(fragment)
            continue
        left = parts[-1]
        if assumption(fragment) and not personal(left) and not ACTION.search(left):
            parts[-1] += " " + fragment
            continue
        if (
            account_context(left)
            and "debit card" in canonical(fragment)
            and not personal(fragment)
        ):
            parts[-1] += " " + fragment
            continue
        if re.fullmatch(
            r"(?:for|on|about|regarding) (?:an? |the )?[\w -]{2,45}", left
        ) and not re.search(r"fee|rate|charge|cost|amount|balance", left):
            parts[-1] += " " + fragment
            continue
        if (
            re.search(r"cheque|चेक", left)
            and re.search(r"पहल|first|pehl", left)
            and re.match(r"दूसर|अगली|second|subsequent|doosr", fragment)
            and not PRIVATE.search(fragment)
            and not ACTION.search(fragment)
        ):
            parts[-1] += " and " + fragment
            continue
        if (
            recorded_charge(left)
            and not ACTION.search(fragment)
            and not (
                public_detail(fragment)
                or re.search(
                    r"\b(?:general|published|standard|tariff|usual)\b|सामान्य|प्रकाशित",
                    fragment,
                )
                or personal(fragment)
                and not recorded_charge(fragment)
            )
            and (
                recorded_charge(fragment)
                or not domain(fragment)
                or re.search(r"whose|where|किस|kiske", fragment)
            )
        ):
            parts[-1] += " and " + fragment
            continue
        change = personal(left) != personal(fragment)
        before, after = domain(left), domain(fragment)
        if (
            before
            and after
            and before != after
            and personal(left)
            and personal(fragment)
            and recorded_charge(left) != recorded_charge(fragment)
            and not ACTION.search(q)
        ):
            parts.append(fragment)
            continue
        ask = re.search(
            r"\b(?:what|how|can|need|amount|fee|charge|price|cost|when|date|tenure|status|annual|apply|tell|last|kyc|charges|quota|policy|suspend|earns|earned|covered|eligible|renewal|interest|discount|is there|exact|limit|maximum|minimum|rate|points|kitn\w*|bata\w*|kya|check|owe|payout|nominee|renewal|kyc)\b|कितन|क्या|शुल्क|तारीख|दर |मिलता|राशि|ब्याज|पैसे|देख|सुविधा|जोड़|लगते|महीन",
            fragment,
        )
        complete = re.search(
            r"\b(?:what|how|can|need|amount|fees?|charges?|price|cost|when|date|tenure|interest|balance|limit|लिमिट|सीमा|बैलेंस|emi|status|charges|fees|loan|apply|allowed|redeem|manages|are|opening|account|खाता|ऋण|है|मिलता|चाहिए|सुविधा|ब्याज|redeem|kyc|kitn\w*|bata\w*|kya|check|owe|quota|loan amount)\b|कितन|क्या|शुल्क|तारीख|दर |मिलता|राशि|ब्याज|पैसे|देख|सुविधा|जोड़|लगते|महीन|लोन|खाता",
            left,
        )
        new_request = bool(
            ask and complete and (before or after) and len(fragment.split()) >= 3
        )
        if not ACTION.search(q) and (
            change
            and public_detail(fragment if personal(left) else left)
            or before
            and after
            and before != after
            and public_detail(left)
            and public_detail(fragment)
        ):
            new_request = True
        if (
            change
            and (recorded_charge(left) or recorded_charge(fragment))
            and re.search(
                r"\b(?:published|general|standard|usual|tariff)\b|सामान्य|प्रकाशित",
                fragment if recorded_charge(left) else left,
            )
        ):
            new_request = True
        # A product-policy clause can be a complete question without a
        # question word, even when the personal clause comes first.
        if change and not ACTION.search(q):
            public, owned = (fragment, left) if personal(left) else (left, fragment)
            if (
                PRIVATE.search(owned)
                and len(public.split()) >= 3
                and re.search(
                    r"\b(?:minimum|discount|collateral|security|girvi|zaroori|chahiye|kaun|kon|manages?|eligibility)\b|न्यूनतम|छूट|गिरवी|गारंटी|ज़रूरी|जरूरी|कौन|पात्रता",
                    public,
                )
            ):
                new_request = True
        # Do not divide a comparison, a compound qualifier or a correction.
        if (
            not new_request
            and not (before and after and before != after and ask and complete)
            and not (
                before
                and change
                and (PRIVATE.search(fragment) or ACTION.search(fragment))
            )
        ) or (
            not change
            and re.search(r"compare|versus|differen(?:ce|t)| vs |तुलना|फर्क|अंतर", left)
            and not PRIVATE.search(fragment)
        ):
            parts[-1] += " and " + fragment
        else:
            parts.append(fragment)
    if len(parts) < 2 or sum(bool(ACTION.search(s)) for s in parts) > 1:
        parts = [q]
    items = []
    inherited = ""
    for i, part in enumerate(parts, 1):
        family = domain(part)
        owner = personal(part)
        if not family and inherited:
            if items[-1].private and re.search(
                r"nominee|registered|payout|opening date|खोलने की|तारीख क्या थी", part
            ):
                owner = True
            if owner or not items[-1].private:
                part = (
                    ("my " if owner else "")
                    + inherited
                    + " "
                    + (re.sub(r"^uska ", "", part) if owner else part)
                )
        if family:
            inherited = subject(part)
        items.append(Question(i, part, owner, topic(part)))
    return items


def subject(q):
    keys = terms(q)
    for name in (
        "personal loan",
        "gold loan",
        "home loan",
        "mutual fund",
        "health insurance",
        "debit card",
        "credit card",
        "fd overdraft",
        "fcnr",
        "fd",
        "rd",
        "locker",
        "upi",
        "loan",
        "saving",
        "card",
        "emi",
    ):
        if set(name.split()) <= keys:
            return name
    return ""


def status(kind):
    return {
        "answer": "answer",
        "read": "answer",
        "applied": "answer",
        "handoff": "transfer",
        "acknowledged": "transfer",
        "receipt_pending": "transfer",
        "pending": "transfer",
        "verify": "verify",
        "confirm": "confirm",
    }.get(kind, kind)


def outcomes(q, kind):
    """Project independent parts onto closed event labels without storing a transcript."""
    key = terms(q)
    base = topic(q)
    if kind not in {"read", "answer"}:
        return [base]
    # Coordinated slots can share a source, or a single verified read.
    slots = []
    for feature, cues in (
        ("tenure", {"duration", "tenure", "longest", "समय"}),
        ("amount", {"amount", "smallest", "रकम", "राशि"}),
        ("interest", {"rate", "interest"}),
        ("processing", {"processing"}),
        ("documents", {"document", "kyc"}),
        ("eligibility", {"age", "eligibility"}),
        ("redemption", {"redemption", "redeem"}),
        ("renewal", {"renewal"}),
        ("currency", {"usd", "cad", "eur", "gbp", "pound", "dollar", "currency"}),
        ("status", {"status", "enablement", "enabled"}),
    ):
        if key & cues:
            slots.append(feature)
    if "fd" in key and "rd" in key and "minimum" in key:
        return ["fd minimum", "rd minimum"]
    if "debit" in key and "card" in key and kind == "read":
        channels = key & {"pos", "ecom", "atm"}
        if len(channels) > 1:
            return ["card " + c for c in sorted(channels)]
    if len(slots) < 2:
        return [base]
    return [base.split()[0] + " " + slot for slot in slots]


def missing_public(spans, parts):
    """One proposed question accounts for at most one independent public clause."""
    public = [s for s in spans if not s.private]
    available = set(range(len(public)))
    for p in parts:
        if p.get("type") in ("personal", "action"):
            continue
        question = p["question"].casefold().strip(" ?।.")
        scores = []
        for i, span in enumerate(public):
            text = span.text.strip(" ?।.")
            scores.append((question == text, len(terms(question) & terms(text))))
        if not scores:
            break
        best = max(scores)
        if (best[0] or best[1]) and scores.count(best) == 1:
            available.discard(scores.index(best))
    return [public[i] for i in sorted(available)]
