"""D-075. One whole-corpus turn and at most one batch of price corrections."""

import json
import re
from decimal import Decimal
from functools import cache

from dialogue.answers import DIGEST, Reply, approved, approved_passages, say
from dialogue.binding import FREE, attributes
from dialogue.cache_checks import literal, normalize, quantities
from dialogue.cache_writer import public_only
from dialogue.conditions import senior_rule
from dialogue.evidence import LANG
from dialogue.grounding import Rejected
from dialogue.planner import ACTIONS, READS, instructions
from dialogue.tariffs import slots
from dialogue.teams import canonical_team, team
from kb.facets import age, numeric
from kb.rate_table import key, matches, publication
from kb.retrieve import canonical
from voice.early import current_claim
from voice.timing import mark

SYSTEM = """You are AU Small Finance Bank's voice assistant (SIMULATED). Answer ONLY from the knowledge base below.
Each line is: [passage_id] section path :: text.
This is a phone conversation: use earlier turns for context (follow-ups, corrections, changed conditions — the latest condition the caller gives wins).
Rules: answer every part of the caller's latest turn in the caller's language (English, Hindi in Devanagari, or Hinglish in Roman script), briefly, for speech.
Respect every condition the caller has stated (age/senior citizen, customer category, product variant, account type, tenure, amount, inward/outward, callable/non-callable). If the KB distinguishes a condition the caller has not given, ask one short clarifying question for that part.
For each fact you state, give a claim with: passage_id, a VERBATIM quote copied exactly from that passage's text that contains the fact's numbers, and the spoken wording.
If a part is not in the KB, say so for that part ("not_in_kb") and offer help — never guess.
Return JSON: {"parts":[{"question":"...","status":"answered|clarify|not_in_kb","claims":[{"passage_id":"...","quote":"...","say":"..."}],"clarify":"..."}],"reply":"<full spoken reply>"}

KNOWLEDGE BASE:
"""


@cache
def prefix():
    return SYSTEM + "\n".join(
        f"[{p['id']}] {' > '.join(p.get('section') or [])} :: {p['text']}"
        for p in approved_passages().values()
    )


def unique(lines):
    sentences = {}
    for line in lines:
        for sentence in re.split(r"(?<=[.!?।])\s+", line.strip()):
            if sentence:
                sentences.setdefault(sentence.casefold(), sentence)
    return " ".join(sentences.values())


@cache
def source_rows():
    result = {}
    for row in publication()["rows"]:
        result.setdefault(row["source_passages"][0], []).append(row)
    return result


def requested_attribute(rows, text):
    tags = attributes(text)
    if re.search(r"minimum balance|\b[am]qb\b|\bamb\b|न्यूनतम बैलेंस", text):
        tags.add("minimum balance")
    if re.search(r"interest|\brate\b|ब्याज|दर", text) and not tags:
        tags.add("rate")
    return [r for r in rows if any(r["attribute"].startswith(t) for t in tags)]


def caller_age(text):
    explicit = age(text)
    if explicit is not None:
        return explicit
    match = re.search(
        r"(?:dad|father|mother|mom|papa|mummy|पापा|पिता|माँ|माता)\s*(?:is |are |ki |की )?(\d{2,3})\b",
        numeric(text),
    )
    return int(match[1]) if match else None


def conditions(rows, question, history, spoken):
    """Infer the lookup identity from the cited cell and conditions from public turns."""
    scoped = requested_attribute(rows, question) or rows
    scoped = requested_attribute(scoped, spoken) or scoped
    product = scoped[0]["product"]
    family = scoped[0]["family"]
    pool = [
        r
        for r in publication()["rows"]
        if r["product"] == product
        and r["family"] == family
        and r["attribute"] in {x["attribute"] for x in scoped}
    ]
    case = {}
    years = None
    for q in [*(q for q, _ in history), question]:
        if (n := caller_age(q)) is not None:
            years = n
        try:
            case = slots(
                {
                    "product": product,
                    "family": family,
                    "attribute": scoped[0]["attribute"],
                },
                q,
                case,
            )
        except ValueError:
            continue
        labels = {
            r["variant"]
            for r in pool
            if r["variant"]
            and re.search(r"\b" + re.escape(key(r["variant"])) + r"\b", canonical(q))
        }
        if labels:
            case["variant"] = max(labels, key=len) if len(labels) == 1 else ""
        for name in ("location_category", "size", "currency", "channel", "occurrence"):
            choices = {
                str(r["conditions"][name]) for r in pool if name in r["conditions"]
            }
            hits = [
                v
                for v in choices
                if re.search(r"\b" + re.escape(v) + r"\b", canonical(q))
            ]
            if len(hits) == 1:
                case[name] = hits[0]
    senior = (
        family == "deposit"
        and any(r["attribute"] == "rate" for r in scoped)
        and years is not None
        and years >= senior_rule()[0]
    )
    if senior:
        case["customer_category"] = "senior"
    elif product == "fd" and {"senior", "regular"} <= set(canonical(question).split()):
        case.pop("customer_category", None)
        for category in ("senior", "regular"):
            if category in set(canonical(spoken).split()):
                case["customer_category"] = category
                break

    def eligible(r):
        return (not case.get("variant") or r["variant"] == case["variant"]) and matches(
            r, case
        )

    selected = [r for r in scoped if eligible(r)]
    if not selected:
        selected = [r for r in pool if eligible(r)]
    return selected, senior


def check(claim, question, history):
    row = approved_passages().get(claim["passage_id"])
    quote = literal(claim["quote"])
    spoken = claim["say"].strip()
    if not row or not quote or quote not in literal(row["text"]):
        return "quote", []
    words = normalize(spoken)
    try:
        values = quantities(words)
        cited = quantities(normalize(quote))
    except Rejected:
        return "number", []
    prices = {(v, u) for v, u in values if u in ("money", "%")}
    if re.search(FREE, words):
        prices.add((Decimal(0), "money"))
    rows = source_rows().get(row["id"], [])
    if (
        rows
        and not prices
        and re.search(r"fee|charge|limit|balance|शुल्क|सीमा|फीस", words)
    ):
        prices = {(v, "money") for v, u in values if not u}
    if prices and (
        rows
        or re.search(
            r"rate|fee|charge|minimum balance|limit|ब्याज|दर|शुल्क|सीमा|फीस", words
        )
    ):
        allowed, senior = (
            conditions(rows, question, history, words) if rows else ([], False)
        )
        # Amounts in a percentage band can be principals or slab boundaries.
        if any(u == "%" for _, u in prices) and not any(
            r["unit"] == "INR" for r in allowed
        ):
            prices = {(v, u) for v, u in prices if u == "%"}
        if senior and re.search(r"\bregular\b|सामान्य|नियमित", words):
            return "senior", allowed
        if any(
            not any(
                r["unit"] == ("%" if unit == "%" else "INR")
                and Decimal(str(r["value"])) == value
                for r in allowed
            )
            for value, unit in prices
        ):
            return "senior" if senior else "table", allowed
    if not {v for v, _ in values} <= {v for v, _ in cited}:
        return "number", []
    return "", []


def offer(lang, target):
    return say(
        lang,
        "handoff",
        "I can't confirm that part.",
        "मैं इस हिस्से की पुष्टि नहीं कर सकती।",
        "Main yeh hissa confirm nahi kar sakti.",
        target,
    )


def propose(model, q, lang, history, complete, schema, part):
    caller = public_only(q, planning=True)
    prior = list(history or ())
    diag = {
        "stage": "grounding",
        "kb_hash": DIGEST,
        "tier": "probe",
        "status": "error",
        "rejections": [],
        "mismatches": 0,
        "retries": 0,
        "drops": 0,
    }
    data = {
        "mode": "CACHE",
        "planning": True,
        "caller": caller,
        "history": prior,
        "reply_language": LANG[lang],
    }

    def request():
        mark("writer_start")
        prompt = prefix().replace(
            SYSTEM[SYSTEM.index("If a part") : SYSTEM.index("KNOWLEDGE BASE")],
            instructions() + "\n\n",
        )
        draft = complete(model, "writer", prompt, data, schema, 1800)
        mark("checker")
        return draft["parts"]

    try:
        if not caller or not approved():
            raise Rejected("unsafe")
        parts = request()
        # Bind ages to the caller, including a shared age outside a subquestion.
        context = prior + [(caller, "")] if len(parts) > 1 else prior
        repairs = {}
        valid = {}
        for i, p in enumerate(parts):
            for j, c in enumerate(p.get("claims", [])):
                reason, rows = check(
                    c, caller if len(parts) == 1 else p["question"], context
                )
                if reason:
                    diag["rejections"].append(reason)
                if reason in ("table", "senior"):
                    repairs[i, j] = [
                        {
                            "passage_id": r["source_passages"][0],
                            "variant": r["variant"],
                            "attribute": r["attribute"],
                            "conditions": r["conditions"],
                            "value": r["value"],
                            "unit": r["unit"],
                        }
                        for r in rows
                    ]
                valid[i, j] = not reason
        if repairs:
            diag.update(mismatches=len(repairs), retries=1)
            data = data | {
                "correction": "Retry the same turn. For each listed part and claim (1-based), only these rows are allowed. Keep the same order. "
                + json.dumps(
                    [
                        {"part": i + 1, "claim": j + 1, "rows": rows}
                        for (i, j), rows in repairs.items()
                    ],
                    ensure_ascii=False,
                )
            }
            try:
                retry = request()
            except Rejected:
                retry = []
            for (i, j), allowed in repairs.items():
                if i < len(retry) and j < len(retry[i].get("claims", [])):
                    c = retry[i]["claims"][j]
                    reason, _ = check(
                        c, caller if len(parts) == 1 else parts[i]["question"], context
                    )
                    if not reason and any(
                        r["passage_id"] == c["passage_id"] for r in allowed
                    ):
                        parts[i]["claims"][j] = c
                        valid[i, j] = True
                diag["drops"] += int(not valid[i, j])
        result = []
        for i, p in enumerate(parts):
            question = p["question"].strip().casefold() or caller
            kind = p.get("type")
            if kind in {"personal", "action"}:
                name = p.get("intent", p.get("personal_field", ""))
                if kind == "personal":
                    field = READS.get(
                        name, name if name in READS.values() else "unavailable"
                    )
                    result.append(part(question, kind, None, field))
                elif name in ACTIONS:
                    result.append(part(question, kind, None, name))
                else:
                    result.append(part(question, "not_in_kb", offer(lang, "Cards")))
                continue
            sources = {}
            lines = []
            for j, c in enumerate(p.get("claims", [])):
                if valid[i, j]:
                    pid = c["passage_id"]
                    sources[pid] = approved_passages()[pid]
                    lines.append(c["say"])
            status = p.get("status", p.get("type"))
            if status == "clarify" and p.get("clarify"):
                lines.append(p["clarify"])
            if text := unique(lines):
                result.append(
                    part(
                        question,
                        "public",
                        Reply(
                            lang,
                            "clarify" if status == "clarify" else "answer",
                            text,
                            citations=tuple(sources.values()),
                        ),
                    )
                )
            if (
                not text
                or status == "not_in_kb"
                or any(k == i and not valid[k, j] for k, j in repairs)
            ):
                target = team(question)
                proposed = canonical_team(p.get("team"))
                if target == "General" or proposed in {"Disputes", "Fraud"}:
                    target = proposed
                result.append(part(question, "not_in_kb", offer(lang, target)))
        if not result:
            raise Rejected("empty")
        speech = unique(p.reply.text for p in result if p.kind == "public")
        if history is not None:
            history.append((caller, speech or ""))
            del history[:-12]
        if (
            speech
            and (publish := current_claim.get())
            and result[0].reply
            and result[0].reply.citations
        ):
            mark("first_claim")
            publish(speech, lang, result[0].reply.citations[0])
        diag["status"] = "checked"
        return result
    except (Rejected, ValueError, KeyError, TypeError, AttributeError) as exc:
        diag["rejections"].append(type(exc).__name__)
        return [part(q, "not_in_kb", offer(lang, team(q)))]
    finally:
        mark("grounding_end")
        model.samples.append(diag)
