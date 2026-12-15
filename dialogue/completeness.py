"""Completion gates shared by streaming and final public replies."""

import re
from functools import cache

from dialogue.answers import approved_passages, say
from dialogue.binding import FREE, modes
from dialogue.cache_checks import normalize, quantities
from dialogue.conditions import CARDS, LOANS, SAVINGS
from dialogue.grounding import Rejected

COMPARISON = re.compile(
    r"\b(?:compare|versus|vs|both|difference|dono|farak|cheaper|higher|lower)\b|तुलना|अंतर|दोनों",
    re.IGNORECASE,
)
AXES = (
    CARDS,
    SAVINGS,
    LOANS,
    {"regular", "senior"},
    {"credit", "debit"},
    {"nre", "nro", "domestic"},
    {"inward", "outward"},
    {"callable", "noncallable"},
    {"fd", "rd", "saving", "current"},
    {"neft", "imps", "rtgs", "upi"},
    {"first", "second"},
    {"processing", "foreclosure", "joining", "annual", "renewal"},
)


def sentence(text, lang="en"):
    # Never join an orphan continuation to a different passage.
    if re.search(
        r"(?:^|[.!?।]\s+)(?:or|and|but|including|such as|which|ya|aur)\s|(?:^|[।.]\s+)(?:या|और|जिसमें)\s|^[,;:]|[,;:]$|\b(?:and|or|of|for|the|with)\s*[.]?$",
        text,
        re.IGNORECASE,
    ):
        raise Rejected("fragment")
    if lang == "en" and not re.search(
        r"\b(?:is|are|were|was|will|would|shall|should|can|may|must|do|does|has|have|need|needs|requires?|offers?|earns?|includes?|covers?|provides|holds?|runs|ranges?|pays?|allows?|applies|qualifies|supports?|manages?|helps?|keeps?|lets?|works?|takes?|gets?|use|uses|receive|receives|go|goes)\b",
        text,
        re.IGNORECASE,
    ):
        # A quoted noun phrase must not be spliced into the preceding sentence.
        # Frame it as a listed item, without inferring eligibility or approval.
        if re.match(r"^(?:provide|allow|support|enable|help) ", text, re.IGNORECASE):
            text = "The listed purpose is to " + text[0].lower() + text[1:]
        elif re.match(r"^for ", text, re.IGNORECASE):
            text = "The guide lists " + text[4:]
        elif re.match(r"^no .+ required[.]?$", text, re.IGNORECASE):
            text = re.sub(r" required([.]?)$", r" is required\1", text)
        elif len(text.split()) <= 10:
            text = "The guide lists " + text
        else:
            raise Rejected("fragment")
    return text if text.endswith((".", "!", "?", "।")) else text + "."


def attribute(question, proposed=None):
    keys = modes(question)
    if keys & {"fee", "charge", "markup", "penalty", "शुल्क", "फीस"}:
        return "fee"
    if keys & {"rate", "interest", "ब्याज", "दर", "byaj"}:
        return "rate"
    if keys & {"limit", "सीमा", "लिमिट"}:
        return "limit"
    if "balance" in keys and keys & {"minimum", "required", "average", "maintain"}:
        return "balance"
    return proposed if proposed in ("fee", "rate", "limit") else "other"


def supplies(attr, claim):
    if claim.get("role") == "context":
        return False
    text = normalize(claim["say"])
    units = {u for _, u in quantities(text)}
    if attr == "rate":
        return "%" in units or bool(
            re.search(r"no interest|interest.free|ब्याज नहीं", text)
        )
    if attr in ("fee", "limit", "balance"):
        if re.search(r"minimum deposit|deposit slab|effective date|न्यूनतम जमा", text):
            return False
        return bool(
            units
            or re.search(FREE + r"|waived|unlimited|no minimum|no limit|माफ", text)
        )
    return True


def missing_side(question, spoken, count):
    keys = modes(question)
    for axis in AXES:
        wanted = keys & axis
        if len(wanted) >= 2 and (
            COMPARISON.search(question) or re.search(r"\b(and|aur)\b|और", question)
        ):
            absent = wanted - modes(spoken)
            if absent:
                return " / ".join(sorted(absent))
    if count == 1 and re.search(r"\b(?:versus|vs)\b", question, re.IGNORECASE):
        return "other"
    return ""


@cache
def corpus():
    return " ".join(
        " ".join([*p["section"], p["text"]]) for p in approved_passages().values()
    ).casefold()


def options(part, lang):
    # Only speak short literal KB labels, never the free-form draft prompt.
    labels = part.get("options")
    if not labels:
        labels = re.split(
            r"\s+(?:or|ya|या)\s+",
            part.get("clarify", "").strip(" ?।"),
            flags=re.IGNORECASE,
        )
    if not isinstance(labels, list) or not 2 <= len(labels) <= 5:
        return None
    if not all(
        isinstance(v, str)
        and re.fullmatch(r"[a-zA-Zऀ-ॿ][a-zA-Zऀ-ॿ +/-]{0,35}", v)
        and re.search(r"(?<!\w)" + re.escape(v.casefold()) + r"(?!\w)", corpus())
        for v in labels
    ):
        return None
    if len({v.casefold() for v in labels}) != len(labels):
        return None
    return say(
        lang,
        "clarify",
        " or ".join(labels) + "?",
        " या ".join(labels) + "?",
        " ya ".join(labels) + "?",
    )
