"""Atomic composition. Never speak a writer-supplied financial value."""

import re

from dialogue.answers import Reply, approved, approved_passages, say
from dialogue.grounding import Rejected, check_clause, quantities, vocabulary
from dialogue.relations import relations
from kb.pack import allowed, product
from kb.retrieve import UNSAFE, VARIANTS, body, section, terms
from kb.search import DATE
from kb.support import SUPPORT

# Only known attributes may be interpolated in an information gap.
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
FOCUS = frozenset(
    [
        "age",
        "tenure",
        "interest",
        "processing",
        "fee",
        "document",
        "eligibility",
        "balance",
        "insurance",
        "discount",
        "reward",
        "cashback",
        "lounge",
        "penalty",
        "maintenance",
        "revolving",
        "joining",
        "waiver",
        "issuance",
        "premium",
        "foreclosure",
        "prepayment",
        "income",
        "ltv",
        "purity",
        "carat",
        "collateral",
        "instalment",
        "rent",
        "redemption",
        "conversion",
        "withdrawal",
        "advance",
        "overlimit",
        "markup",
        "duplicate",
        "replacement",
        "inward",
        "outward",
        "renewal",
        "maturity",
        "deposit",
        "amount",
        "limit",
        "payment",
        "late",
        "tax",
        "nomination",
        "refund",
        "delivery",
        "cheque",
        "transfer",
        "currency",
        "investment",
        "kyc",
        "ownership",
        "suitability",
        "purpose",
        "coverage",
    ]
)


def team(question):
    keys = terms(question)
    for name, words in (
        ("Cards", {"card", "vetta", "altura", "zenith", "emi", "overlimit"}),
        ("Loans", {"loan", "tractor", "collateral"}),
        ("Deposits", {"fd", "rd", "fcnr", "deposit"}),
        ("Accounts", {"saving", "account", "balance"}),
        ("Payments", {"imps", "rtgs", "neft", "cheque"}),
    ):
        if keys & words:
            return name
    return "Customer Support"


def focus(text):
    keys = terms(text)
    if "minimum" in keys and keys & {"rd", "fd", "loan", "fcnr"} and not keys & FOCUS:
        keys.add("amount")
    if "sector" in keys or "क्षेत्र" in text or "purpose" in keys:
        keys.add("purpose")
    if "renovation" in keys or "repair" in keys:
        keys.add("purpose")
    if "owner" in keys or "own" in keys:
        keys.add("ownership")
    if "suitable" in keys or "suit" in keys:
        keys.add("suitability")
    if (
        "loan" in keys
        and "maximum" in keys
        and not keys & {"age", "interest", "processing", "rate", "fee"}
    ):
        keys.add("amount")
    if "debit" in keys and "card" in keys and ("नाम" in text or "name" in keys):
        keys.add("card_name")
    if "rate" in keys and "fee" not in keys:
        keys.add("interest")
    if "carat" in keys:
        keys.add("purity")
    if "instalment" in keys:
        keys.add("amount")
    if "fee" in keys and keys & {
        "processing",
        "conversion",
        "redemption",
        "advance",
        "overlimit",
        "markup",
        "late",
        "inward",
        "outward",
        "replacement",
        "duplicate",
        "rent",
    }:
        keys.remove("fee")
    if keys & {
        "purity",
        "age",
        "document",
        "instalment",
        "tenure",
        "withdrawal",
        "interest",
        "processing",
        "balance",
        "fee",
        "penalty",
        "collateral",
        "rent",
        "insurance",
        "discount",
        "lounge",
        "conversion",
        "advance",
        "redemption",
    }:
        keys.discard("deposit")
    return keys & (FOCUS | {"card_name"})


def responsive(q, p, claim):
    """Require the requested product and an actual attribute, not a nearby row."""
    keys = terms(q)
    title = section(p)
    source = terms(title + " " + body(p))
    variants = keys & VARIANTS
    # Shared headings like "annual fees" cannot select a card variant.
    if p["page"] and p["section"][-1] == "Annual fees":
        name = terms(body(p).split("|")[0]) - {"credit", "card"}
        if not name or not name <= keys:
            raise Rejected("variant")
    if p["page"] and p["section"][0] == "Domestic savings account":
        named = terms(body(p).split("|")[0]) - {"account", "saving", "deposit", "bank"}
        if not named & keys:
            raise Rejected("variant")
    if variants and not variants & source:
        raise Rejected("variant")
    if (
        "world" in keys
        and "world" not in source
        or "world" in terms(title)
        and "world" not in keys
    ):
        raise Rejected("variant")
    for group in (
        {"credit", "debit"},
        {"fd", "rd", "fcnr"},
        {"gold", "personal", "education", "tractor", "car"},
        {"new", "used"},
        {"ace", "ultra"},
    ):
        if keys & group and source & group and not keys & group & source:
            raise Rejected("variant")
    if "loan" in keys and "loan" not in source and not p["id"].startswith("rates-4-0-"):
        raise Rejected("variant")
    if "fd" in keys and "fd" not in source and not keys & {"rd", "saving", "fcnr"}:
        raise Rejected("variant")
    if "card" in keys and "card" not in source and not keys & {"saving", "account"}:
        raise Rejected("variant")
    if (
        "nro" in keys
        and "nre" in keys
        and p["id"] == "casa-p812"
        and not re.search(r"nro\s+(?:to|se|से)\s+nre", q, re.IGNORECASE)
    ):
        raise Rejected("direction")
    if "senior" in keys and "saving" in keys and "senior" not in source:
        raise Rejected("variant")
    if (
        "women" in keys
        and "saving" in keys
        and not keys & {"balance", "fee", "existing"}
        and p["id"] != "casa-p504"
    ):
        raise Rejected("discontinued")
    if "kid" in keys and "age" in keys and (("card" in keys) != ("card" in source)):
        raise Rejected("attribute")
    if "card" in keys and "loan" not in keys and "loan" in terms(p["section"][0]):
        raise Rejected("variant")
    if "loan" in keys and "card" not in keys and "card" in terms(p["section"][0]):
        raise Rejected("variant")
    if "locker" in keys and "locker" not in source:
        raise Rejected("variant")
    if (
        "locker" in keys
        and "insurance" in keys
        and not re.search(
            r"locker.{0,25}(?:insurance|insured)|insurance.{0,25}locker",
            body(p),
            re.IGNORECASE,
        )
    ):
        raise Rejected("attribute")
    if "insurance" in keys and "amount" in keys and not any(c.isdigit() for c in claim):
        raise Rejected("attribute")
    if (
        "insurance" in keys
        and "insurance" not in source
        and not (
            (focus(q) & focus(claim))
            - {"amount", "fee", "limit", "deposit", "eligibility"}
        )
    ):
        raise Rejected("attribute")
    if "loan" in keys and "gold" in keys and "gold" not in source:
        raise Rejected("variant")
    if not keys & source:
        raise Rejected("weak")
    asked = focus(q)
    supplied = focus(claim)
    if (
        "debit" in keys
        and "card" in keys
        and ("नाम" in q or "name" in keys)
        and "card" in terms(claim)
    ):
        supplied.add("card_name")
    if (
        "free" in keys
        and "fee" in supplied
        and not keys & {"fee", "charge"}
        and "free" not in terms(claim)
    ):
        raise Rejected("attribute")
    if "waiver" in keys and "waiver" not in supplied:
        raise Rejected("attribute")
    if "premium" in keys and "insurance" in keys and "premium" not in supplied:
        raise Rejected("attribute")
    if "advance" in supplied and "exempt" in terms(claim):
        supplied.add("discount")
    if "maintenance" in keys and not "maintenance" in supplied and "fee" in keys:
        raise Rejected("attribute")
    if (
        "fee" in keys
        and "card" in keys
        and "annual" in keys
        and not terms(claim) & {"annual", "lifetime"}
    ):
        raise Rejected("frequency")
    if "joining" in keys and "joining" not in supplied:
        raise Rejected("attribute")
    if "markup" in keys and "markup" not in supplied:
        raise Rejected("attribute")
    if asked and not asked & supplied:
        raise Rejected("attribute")
    # Do not let a generic word like 'fee' or 'amount' substitute for a specific service.
    strict = asked - {
        "fee",
        "amount",
        "limit",
        "deposit",
        "payment",
        "transfer",
        "eligibility",
    }
    if (
        strict
        and not strict & supplied
        and not (
            {"amount", "limit"} & asked & supplied
            and re.search(r"\band\b|\baur\b|और", q, re.IGNORECASE)
        )
    ):
        raise Rejected("attribute")
    if (
        "age" in asked
        and "age" in supplied
        and ("application" in keys) != ("maturity" in keys)
        and ("maturity" in keys) != ("maturity" in terms(claim))
    ):
        raise Rejected("condition")
    if "annual" in keys and "monthly" in claim.lower() and "fee" in supplied:
        raise Rejected("frequency")
    if "monthly" in q.lower() and "annual" in claim.lower() and "fee" in supplied:
        raise Rejected("frequency")
    return supplied


def choices(p, q, language):
    for fact in relations(p, q):
        # A product-only match cannot justify an arbitrary charge. Require
        # an explicit feature, or a synonym that identifies this very field.
        if not focus(q) and not terms(q) & terms(fact.attribute):
            continue
        try:
            responsive(q, p, " ".join(fact.slots()))
        except Rejected:
            continue
        yield [*fact.slots(), fact.spoken(language)]


def check_part(q, lang, rows, part):
    names = ("subject", "attribute", "value", "qualifiers", "text")
    if not isinstance(part, dict) or set(part) != {"ids", *names}:
        raise Rejected("shape")
    ids = part["ids"]
    if (
        not isinstance(ids, list)
        or not 1 <= len(ids) <= 5
        or not all(isinstance(k, str) and k in rows for k in ids)
    ):
        raise Rejected("citation")
    if len(set(ids)) != len(ids):
        raise Rejected("citation")
    # Order is immaterial. Require the exact set of linked evidence before
    # rendering. Never supply an omitted page on the writer's behalf.
    for anchor in ids:
        if anchor in SUPPORT and set(ids) == {anchor, *SUPPORT[anchor]}:
            ids = [anchor, *SUPPORT[anchor]]
            break
    sources = [rows[k] for k in ids]
    if any(
        p != approved_passages().get(p["id"])
        or not allowed(q, p)
        or p["page"]
        and p["effective_date"] != DATE
        for p in sources
    ):
        raise Rejected("citation")
    if not all(isinstance(part[k], str) and len(part[k]) <= 300 for k in names):
        raise Rejected("shape")
    slots = [part[k] for k in names]
    p = sources[0]
    if tuple(ids[1:]) == SUPPORT.get(ids[0], ()):
        for candidate in choices(p, q, lang):
            if candidate == slots or (
                not p["page"]
                and len(ids) == 1
                and candidate[:-1] == slots[:-1]
                and slots[-1] == body(p)
            ):
                return candidate[-1], sources, responsive(q, p, " ".join(candidate[:4]))
    # No fall-through from a changed amount, qualifier or table cell into prose.
    if any(s["page"] or list(relations(s, q)) or "-t" in s["id"] for s in sources):
        raise Rejected("relation")
    if len({product(s) for s in sources}) != 1:
        raise Rejected("subject")
    text = part["text"].strip()
    source = " ".join(section(s) + " " + body(s) for s in sources)
    if any(UNSAFE.search(x) for x in slots) or "|" in text:
        raise Rejected("unsafe")
    if re.search(
        r"\d|₹|%|\b(?:rs|inr|lakh|crore)\b", " ".join(slots), re.IGNORECASE
    ) or quantities(text):
        raise Rejected("unbound_quantity")
    if any(re.search(r"\d|₹|%", body(s)) for s in sources):
        raise Rejected("unbound_quantity")
    # A multi-row list may combine adjacent facts only when each adds evidence.
    if any(not terms(body(s)) & terms(part["value"] + " " + text) for s in sources):
        raise Rejected("unused_source")
    if not terms(part["subject"]) & terms(section(p)) or not terms(
        part["attribute"]
    ) & terms(source + " " + q):
        raise Rejected("subject")
    if vocabulary(part["qualifiers"] + " " + part["value"]) - vocabulary(source):
        raise Rejected("unbound_prose")
    if not terms(part["value"]) & terms(source):
        raise Rejected("value")
    if (
        lang == "hi"
        and not re.search("[अ-ह]", text)
        or lang != "hi"
        and re.search("[अ-ह]", text)
    ):
        raise Rejected("language")
    if lang == "hinglish" and not re.search(
        r"\b(hai|hain|ka|ki|ke|par|mein|liye|chahiye|sakte|hoga)\b", text, re.IGNORECASE
    ):
        raise Rejected("language")
    # Keep lexical and safety checks, but use the union of pinned evidence.
    combined = p | {"text": " ".join(body(s) for s in sources)}
    check_clause(text, combined, q)
    negative = r"\b(no|never|not|without|nahi|nahin|unsecured)\b|नहीं|बिना"
    if bool(re.search(negative, text, re.IGNORECASE)) != bool(
        re.search(negative, combined["text"], re.IGNORECASE)
    ):
        raise Rejected("polarity")
    for src, spoken in (
        (r"\bonly\b", r"\bonly|sirf|केवल|सिर्फ"),
        (r"\bmay\b", r"\bmay|might|sakt|सक"),
        (r"\bgenerally\b", r"generally|usually|आम तौर|aam taur"),
    ):
        if re.search(src, combined["text"], re.IGNORECASE) and not re.search(
            spoken, text, re.IGNORECASE
        ):
            raise Rejected("condition")
    # Prose may not import an ungrounded attribute from the question. When
    # there is no recognised focus, require content beyond a shared product.
    if not focus(q):
        from dialogue.coverage import FRAME

        cues = (
            terms(q)
            - FRAME
            - terms(p["section"][0])
            - {
                "feature",
                "benefit",
                "detail",
                "offer",
                "available",
                "service",
                "include",
                "account",
                "card",
                "loan",
                "saving",
            }
        )
        if (
            cues
            and not cues & terms(source)
            and not vocabulary(" ".join(cues)) & vocabulary(source)
        ):
            raise Rejected("attribute")
    supplied = responsive(q, combined, source + " " + text)
    return text, sources, supplied


def compose(q, lang, candidates, output, diagnostic):
    if (
        not approved()
        or not isinstance(output, dict)
        or set(output) != {"claims", "missing"}
    ):
        raise Rejected("shape")
    parts, missing = output["claims"], output["missing"]
    if (
        not isinstance(parts, list)
        or len(parts) > 6
        or not isinstance(missing, list)
        or not all(isinstance(k, str) and k in ATTRIBUTES for k in missing)
    ):
        raise Rejected("shape")
    rows = {p["id"]: p for p in candidates}
    lines = []
    cited = {}
    supplied = set()
    failures = diagnostic["rejections"] = []
    for part in parts:
        try:
            line, sources, attributes = check_part(q, lang, rows, part)
            if line in lines:
                continue
            if sum(map(len, lines)) + len(line) > 580:
                raise Rejected("length")
            lines.append(line)
            supplied.update(attributes)
            cited.update({p["id"]: p for p in sources})
        except Rejected as exc:
            failures.append(str(exc))
    if not lines:
        raise Rejected(failures[0] if failures else "abstain")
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
    asked = focus(q)
    gaps = sorted(
        (asked & ATTRIBUTES.keys()) - supplied - {"amount", "fee", "eligibility"}
    )
    # A duplicated field in the missing list cannot retract a verified
    # answer. Preserve an explicit 'other' for gaps outside the vocabulary.
    missing = [k for k in missing if k not in supplied and (k in asked or k == "other")]
    if "balance" in supplied and terms(q) & {
        "average",
        "period",
        "quarter",
        "quarterly",
        "month",
    }:
        for code, explanation in (
            (
                "AMB",
                ("average monthly balance", "औसत मासिक बैलेंस", "average monthly balance"),
            ),
            (
                "AQB",
                (
                    "average quarterly balance",
                    "औसत तिमाही बैलेंस",
                    "average quarterly balance",
                ),
            ),
        ):
            if code in text:
                text = text.replace(
                    code, explanation[("en", "hi", "hinglish").index(lang)]
                )
    if failures or missing or gaps:
        diagnostic["partial"] = True
        gap = (gaps or missing or ["other"])[0]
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
