"""Evidence-bound composition for public replies. The model cannot dispatch actions."""

import re

from dialogue.answers import Reply, approved, approved_passages, say
from dialogue.conditions import (
    CARDS,
    SAVINGS,
    bind_columns,
    category,
    column_label,
    relation,
    scope,
    senior_rule,
)
from dialogue.grounding import Rejected
from dialogue.teams import team
from kb.facets import age, slab, tenures
from kb.retrieve import UNSAFE, section, terms
from kb.search import DATE

ATTRIBUTES = {
    "age": ("age", "उम्र", "age"),
    "tenure": ("tenure", "अवधि", "tenure"),
    "interest": ("interest", "ब्याज", "interest"),
    "processing": ("processing fees", "प्रोसेसिंग शुल्क", "processing fee"),
    "fee": ("fees", "शुल्क", "charges"),
    "document": ("documents", "दस्तावेज़", "documents"),
    "eligibility": ("eligibility", "पात्रता", "eligibility"),
    "balance": ("balance requirement", "बैलेंस की शर्त", "balance requirement"),
    "amount": ("amount", "राशि", "amount"),
    "insurance": ("insurance", "बीमा", "insurance"),
    "discount": ("discount", "छूट", "discount"),
    "reward": ("rewards", "रिवॉर्ड", "rewards"),
    "cashback": ("cashback", "कैशबैक", "cashback"),
    "lounge": ("lounge access", "लाउंज की सुविधा", "lounge access"),
    "penalty": ("penalty", "जुर्माना", "penalty"),
    "other": ("the remaining details", "बाकी जानकारी", "baaki details"),
}


# Attribute families describe terminology across the whole corpus. Generic
# prices or shared product names are not enough for a specific question.
FEATURES = (
    {"age", "eligibility", "year"},
    {"document", "documentation", "kyc", "proof", "aadhaar", "pan"},
    {"interest", "rate", "payout", "overdue"},
    {"tenure", "duration", "period", "month", "day", "year"},
    {"conversion", "emi", "repayment", "instalment"},
    {"processing", "administration", "fee", "charge"},
    {"discount", "rent", "rental"},
    {"markup", "currency", "forex"},
    {"replacement", "duplicate", "reissue"},
    {"cashback", "reward", "redemption"},
    {"withdrawal", "advance", "cash"},
    {"opening", "open", "eligibility", "minimum", "deposit", "balance"},
    {"collateral", "unsecured", "pledge"},
    {"insurance", "policy", "cover", "illness", "health"},
    {"payment", "transfer", "upi", "neft", "rtgs", "imps"},
    {"lounge", "access", "visit"},
    {"penalty", "closure", "prepayment", "foreclosure"},
    {"investment", "mutual", "fund", "risk", "diversification"},
)
FOCUS = set().union(*FEATURES) - {
    "year",
    "month",
    "day",
    "period",
    "cash",
    "deposit",
    "payment",
    "credit",
    "access",
    "cover",
    "minimum",
    "health",
    "policy",
    "investment",
}


def relevant(question, subject, aspect, p):
    try:
        scope(question, p, p["text"], "", "")
        attribute(question, p, p["text"])
        return True
    except Rejected:
        return False


def attribute(q, p, quote):
    keys = terms(q)
    source = terms(section(p) + " " + quote)
    for dimension in (
        {"passbook", "पासबुक"},
        {"courier", "कूरियर"},
        {"ambulance", "एम्बुलेंस"},
        {"terminal", "टर्मिनल"},
        {"nominee", "nomination"},
        {"brokerage", "broker"},
        {"suspend", "pause", "suspension"},
        {"sms", "alert"},
        {"diabetes", "diabetic"},
        {"beneficiary"},
        {"quota"},
        {"cutoff", "deadline"},
        {"penalty", "premature"},
        {"employee", "staff", "employer"},
        {"provider", "network"},
        {"expiry", "expire", "expiration", "खत्म"},
    ):
        if keys & dimension and not source & dimension:
            raise Rejected("attribute")
    if (
        keys & {"emi", "instalment"}
        and keys & {"date", "schedule", "तारीख"}
        and keys & {"shift", "change", "moving", "reschedule", "बदल", "बदलवा"}
        and not source & {"schedule", "date", "shift", "reschedule"}
    ):
        raise Rejected("attribute")
    if "rate" in keys and "conversion" in source and "conversion" not in keys:
        raise Rejected("attribute")
    if (
        "insurance" in keys
        and "insurance" not in source
        and not keys & {"tenure", "age", "document", "interest"}
    ):
        raise Rejected("attribute")
    if "joining" in keys and "joining" not in source:
        raise Rejected("attribute")
    if "maintenance" in keys and "maintenance" not in source:
        raise Rejected("attribute")
    if "markup" in keys and "markup" not in source:
        raise Rejected("attribute")
    if "card" in keys and "annual" in keys and "fee" in keys and "annual" not in source:
        raise Rejected("attribute")
    asked = keys & FOCUS
    if p["page"] and re.search(r"₹|Rs\.|INR", quote):
        source.add("fee")
    if (
        keys
        & source
        & {
            "wedding",
            "construction",
            "renovation",
            "consolidation",
            "demat",
            "trading",
            "sector",
            "sustainability",
            "integratedaccount",
        }
    ):
        asked.update(keys & source)
    if (
        asked
        and not (asked & source)
        and not any(asked & group and source & group for group in FEATURES)
    ):
        raise Rejected("attribute")
    if (
        "fee" in keys
        and not (keys & source & {"integratedaccount", "demat", "trading"})
        and not source
        & {
            "fee",
            "rent",
            "markup",
            "price",
            "nil",
            "free",
            "processing",
            "charge",
            "redemption",
            "penalty",
            "advance",
            "rate",
            "conversion",
            "amount",
            "joining",
            "membership",
            "issuance",
        }
        and not p["page"]
    ):
        raise Rejected("attribute")
    if (
        "age" in keys
        and not keys
        & {"document", "tenure", "amount", "eligibility", "purity", "rate", "interest"}
        and not source & {"age", "year"}
    ):
        raise Rejected("attribute")


def check_part(q, lang, rows, part):
    if (
        not isinstance(part, dict)
        or set(part) != {"id", "quote", "aspect", "conditions", "text"}
        or not all(isinstance(v, str) for v in part.values())
    ):
        raise Rejected("shape")
    p = rows.get(part["id"])
    if (
        not p
        or p != approved_passages().get(part["id"])
        or p["page"]
        and p["effective_date"] != DATE
    ):
        raise Rejected("citation")
    # The transport label is not part of the source. Accept only the exact
    # label of this ID (optionally its exact transmitted heading).
    from kb.pack import evidence

    _, date, heading, _ = evidence(p)
    prefix = "# " + heading + (" — " + date if date else "") + "\n"
    quote = part["quote"].strip().removeprefix(prefix).removeprefix(p["id"] + ": ")
    text = part["text"].strip()
    if not quote or quote not in p["text"]:
        raise Rejected("quote")
    if (
        not text
        or len(text) > 340
        or UNSAFE.search(text)
        or "|" in text
        or not part["aspect"].strip()
    ):
        raise Rejected("unsafe")
    if quote.endswith(":") or quote in p["section"] and p["text"] == quote:
        raise Rejected("heading")
    scope(q, p, quote, part["conditions"], text)
    attribute(q, p, quote)
    relation(text, quote)
    bind_columns(q, p, quote, part["conditions"], text)
    if re.search(
        r"\bin (?:certain|selected|some) schemes\b", p["text"], re.IGNORECASE
    ) and not re.search(r"certain|some|select|कुछ|चुनिंदा|kuch", text, re.IGNORECASE):
        raise Rejected("qualifier")
    sources = [p]
    if (slab(p) or "senior" in terms(section(p))) and age(q) is not None:
        sources.append(senior_rule()[1])
    return text, sources, terms(part["aspect"] + " " + text)


def clarify(q, lang, rows):
    """Ask for a discriminating slot before selecting a conditional tariff."""
    keys = terms(q)
    prompts = []
    if (
        "fd" in keys
        and keys & {"rate", "interest", "earn", "return"}
        and not keys & {"rd", "overdraft", "compare", "saving", "penalty", "additional"}
    ):
        if not tenures(q):
            prompts.append(
                (
                    "What FD tenure are you considering?",
                    "एफडी कितने समय की चाहिए?",
                    "FD ka tenure kitna chahiye?",
                )
            )
        elif not category(q) and not keys & {"nre", "nro"}:
            prompts.append(
                (
                    "Regular or senior citizen?",
                    "सामान्य या वरिष्ठ नागरिक?",
                    "Regular ya senior citizen?",
                )
            )
    if (
        keys & {"car", "tractor", "wheeler"}
        and not keys & {"new", "used"}
        and keys & {"rate", "processing", "interest"}
    ):
        prompts.append(
            (
                "Is the vehicle new or used?",
                "गाड़ी नई है या पुरानी?",
                "Gaadi nayi hai ya purani?",
            )
        )
    if (
        "rent" in keys
        and "discount" not in keys
        and any(re.fullmatch(r"[A-Z](?: \| [A-Z])+", p["section"][-1]) for p in rows)
    ):
        if not keys & {"small", "medium", "file", "large"}:
            prompts.append(
                (
                    "Which size, small, medium or large?",
                    "छोटा, मध्यम या बड़ा?",
                    "Small, medium ya large?",
                )
            )
        elif not column_label(q):
            prompts.append(
                (
                    "Which branch category, A, B, C or D?",
                    "शाखा की श्रेणी ए, बी, सी या डी है?",
                    "Branch category A, B, C ya D hai?",
                )
            )
    if (
        "saving" in keys
        and "balance" in keys
        and keys & {"minimum", "average", "maintain"}
        and not keys & {"zero", "compare", "difference"}
    ):
        if not keys & (SAVINGS | {"senior"}):
            prompts.append(
                (
                    "Which savings account variant, for example Value or Kisan?",
                    "कौन सा बचत खाता, जैसे वैल्यू या किसान?",
                    "Kaunsa savings account variant, jaise Value ya Kisan?",
                )
            )
        elif not keys & {"urban", "core"}:
            for p in rows:
                cells = p["text"].split(" | ")
                if (
                    p["section"][-1] == "Urban | Core"
                    and keys & terms(cells[0]) & (SAVINGS | {"senior"})
                    and len(cells) >= 3
                    and cells[-1] != cells[-2]
                ):
                    prompts.append(
                        (
                            "Is the branch Urban or Core?",
                            "शाखा अर्बन है या कोर?",
                            "Branch Urban hai ya Core?",
                        )
                    )
                    break
    if (
        keys & {"markup", "annual"}
        and "card" in keys
        and not keys & (CARDS | SAVINGS | {"compare", "all", "general"})
    ):
        prompts.append(
            (
                "Which card variant, for example Altura or Vetta?",
                "कौन सा कार्ड, जैसे Altura या Vetta?",
                "Kaunsa card variant, jaise Altura ya Vetta?",
            )
        )
    if prompts:
        return say(lang, "clarify", *prompts[0])
    return None


def compose(q, lang, candidates, output, diagnostic):
    if (
        not approved()
        or not isinstance(output, dict)
        or set(output) != {"claims", "missing", "clarify"}
    ):
        raise Rejected("shape")
    parts = output["claims"]
    missing = output["missing"]
    if (
        not isinstance(parts, list)
        or len(parts) > 8
        or not isinstance(missing, str)
        or not isinstance(output["clarify"], str)
    ):
        raise Rejected("shape")
    rows = {p["id"]: p for p in candidates}
    lines = []
    cited = {}
    supplied = set()
    failures = diagnostic["rejections"] = []
    for part in parts:
        try:
            line, sources, features = check_part(q, lang, rows, part)
            if line in lines:
                continue
            if sum(map(len, lines)) + len(line) > 680:
                raise Rejected("length")
            lines.append(line)
            supplied.update(features)
            cited.update({p["id"]: p for p in sources})
        except Rejected as exc:
            failures.append(str(exc))
    if not lines:
        raise Rejected(failures[0] if failures else "abstain")
    if (
        missing
        and not re.search(r"\b(and|aur|also|both)\b|और|साथ|[?।].+\w", q, re.IGNORECASE)
        and not (terms(q) & FOCUS) - terms(missing)
    ):
        raise Rejected("attribute")
    text = " ".join(lines)
    if any(p["page"] for p in cited.values()):
        text += (
            " "
            + {
                "hi": f"{DATE} से लागू।",
                "en": f"Effective {DATE}.",
                "hinglish": f"{DATE} se lagu.",
            }[lang]
        )
    named = terms(missing) & ATTRIBUTES.keys()
    if named and not named & terms(q):
        missing = ""
    if failures or missing:
        diagnostic["partial"] = True
        gap = next(
            (
                key
                for key in ATTRIBUTES
                if key in terms(q)
                and key not in supplied
                and (not missing or key in terms(missing))
            ),
            "other",
        )
        en, hi, mix = ATTRIBUTES[gap]
        return say(
            lang,
            "answer",
            text + f" I can't verify {en}.",
            text + f" मैं {hi} की पुष्टि नहीं कर सकती।",
            text + f" Main {mix} verify nahi kar sakti.",
            team(q),
            tuple(cited.values()),
        )
    return Reply(lang, "answer", text, citations=tuple(cited.values()))
