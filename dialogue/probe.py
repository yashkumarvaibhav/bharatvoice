"""D-075. One whole-corpus turn and at most one batch of price corrections."""

import json
import re
from decimal import Decimal
from functools import cache
from time import monotonic

from dialogue.answers import DIGEST, Reply, approved, approved_passages, say
from dialogue.binding import FREE, attributes
from dialogue.cache_checks import literal, normalize
from dialogue.cache_writer import public_only
from dialogue.conditions import senior_rule
from dialogue.evidence import LANG
from dialogue.grounding import Rejected
from dialogue.planner import ACTIONS, READS, instructions
from dialogue.quantities import caller_age, number_words, supported
from dialogue.routing import clarify, public_followup, public_scope, resolve_team
from dialogue.tariffs import slots
from kb.rate_table import key, matches, publication
from kb.retrieve import canonical
from voice.early import current_claim
from voice.timing import mark

SYSTEM = (
    """You are AU Small Finance Bank's voice assistant (SIMULATED). Answer ONLY from the knowledge base below.
Each line is: [passage_id] section path :: text.
This is a phone conversation: use earlier turns for context (follow-ups, corrections, changed conditions — the latest condition the caller gives wins).
Rules: answer every part of the caller's latest turn in the caller's language (English, Hindi in Devanagari, or Hinglish in Roman script), briefly, for speech.
Respect every condition the caller has stated (age/senior citizen, customer category, product variant, account type, tenure, amount, inward/outward, callable/non-callable). Use the stated standard defaults when applicable.
For each fact you state, give a claim with: passage_id, a VERBATIM quote copied exactly from that passage's text that contains the fact's numbers, and the spoken wording.
"""
    + instructions()
    + """

KNOWLEDGE BASE:
"""
)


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


def selection_text(text):
    return re.sub(r"\bpounds?\b|पाउंड|स्टर्लिंग", "gbp", canonical(text))


def comparison_rows(pool, scoped, case, question, spoken):
    """Bind only dimensions being compared. Never override a single caller selection."""
    from dialogue.conditions import CARDS

    asked, said = selection_text(question), selection_text(spoken)

    def named(value, text):
        return bool(value and re.search(r"\b" + re.escape(value) + r"\b", text))

    for dim in ("size", "currency", "direction", "customer_category"):
        choices = {r["conditions"].get(dim) for r in pool} - {None}
        targets = {v for v in choices if named(v, asked)}
        if len(targets) < 2:
            continue
        case.pop(dim, None)
        matches = {v for v in targets if named(v, said)}
        if not matches:
            matches = {r["conditions"].get(dim) for r in scoped} & targets
        if len(matches) == 1:
            case[dim] = matches.pop()
    variants = {r["variant"] for r in pool if r["variant"]}
    named_variants = {v for v in variants if named(key(v), asked)}
    if (
        len(named_variants) > 1
        or "compare" in asked
        or len(CARDS & set(asked.split())) > 1
    ):
        case.pop("variant", None)
        spoken_variants = {v for v in variants if named(key(v), said)}
        cited = {r["variant"] for r in scoped if r["variant"]}
        if len(cited) == 1:
            case["variant"] = cited.pop()
        elif len(spoken_variants) == 1:
            case["variant"] = spoken_variants.pop()
        elif CARDS & set(said.split()):
            others = {v for v in variants if v.lower().startswith("all other")}
            if len(others) == 1:
                case["variant"] = others.pop()


def condition_state(questions):
    """Latest explicit dimensions, shared with the whole-KB planner."""
    from dialogue.conditions import CARDS, SAVINGS
    from kb.rate_slots import callable_mode

    state = {}
    for question in questions:
        q = canonical(number_words(question))
        directions = set(q.split()) & {"inward", "outward"}
        if len(directions) == 1:
            state["direction"] = directions.pop()
        elif "direction" in state and re.search(
            r"\b(?:reverse|opposite|other way|ulta)\b|उलट|विपरीत", q
        ):
            state["direction"] = (
                "inward" if state["direction"] == "outward" else "outward"
            )
        products = set(q.split()) & (SAVINGS | CARDS)
        if products:
            state["products"] = sorted(products)
        elif "plus" in q.split() and state.get("products"):
            state["products"] = [
                v + "plus" if v + "plus" in CARDS else v for v in state["products"]
            ]
        categories = set(q.split()) & {"regular", "senior"}
        if categories:
            state["categories"] = sorted(categories)
        if (years := caller_age(q)) is not None:
            state["categories"] = ["senior" if years >= senior_rule()[0] else "regular"]
        if re.search(r"callable|premature withdrawal|early withdrawal|समय से पहले", q):
            if re.search(r"non[ -]*callable", q) and re.search(
                r"(?<!non )(?<!non-)\bcallable", q
            ):
                state.pop("callable", None)
            else:
                state["callable"] = callable_mode(q)
    return state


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
        elif re.search(r"\bregular\b|सामान्य|नियमित", canonical(q)):
            years = None
        try:
            case = slots(
                {
                    "product": product,
                    "family": family,
                    "attribute": scoped[0]["attribute"],
                },
                number_words(q),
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
        if not labels:
            labels = {
                r["variant"]
                for r in pool
                if len(key(r["variant"]).split()) > 1
                and key(r["variant"]).split()[-1] in canonical(q).split()
            }
        if labels:
            longest = max(labels, key=len)
            case["variant"] = (
                longest
                if all(
                    key(v) in key(longest) and canonical(q).count(key(v)) <= 1
                    for v in labels
                )
                else ""
            )
        if (
            re.search(r"\b(next|thereafter|subsequent|second)\b|अगली", canonical(q))
            and product == "cheque return"
        ):
            case["occurrence"] = "later"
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
    comparison_rows(pool, scoped, case, question, spoken)
    state = condition_state([q for q, _ in history] + [question])
    if product in {"transfer", "cheque return"} and "direction" in state:
        case["direction"] = state["direction"]
    if "plus" in canonical(question).split() and case.get("variant"):
        plus = [
            r["variant"]
            for r in pool
            if key(r["variant"]) == key(case["variant"]) + "plus"
        ]
        if plus:
            case["variant"] = plus[0]
    if product == "fd" and "callable" in state:
        case["callable"] = state["callable"]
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

    selected = [r for r in pool if eligible(r)]
    if senior and not selected:
        selected = [
            r for r in scoped if r["conditions"].get("customer_category") == "senior"
        ]
    return selected, senior


def check(claim, question, history, *, caller=None):
    row = approved_passages().get(claim["passage_id"])
    quote = literal(claim["quote"])
    spoken = claim["say"].strip()
    if not row or not quote or quote not in literal(row["text"]):
        return "quote", []
    words = normalize(spoken)
    try:
        values, missing = supported(
            spoken, quote, [q for q, _ in history] + [caller or question]
        )
    except Rejected:
        return "number", []
    prices = {(v, u) for v, u in values if u in ("money", "%")}
    if (
        not prices
        and re.search(FREE, words)
        and not re.search(r"free nahi|not free", words)
    ):
        prices.add((Decimal(0), "money"))
    rows = source_rows().get(row["id"], [])
    if (
        rows
        and not prices
        and re.search(r"fee|charge|limit|balance|शुल्क|सीमा|फीस", words)
    ):
        prices = {(v, "money") for v, u in values if not u}
    if rows and prices:
        allowed, senior = conditions(rows, question, history, words)
        if senior and (
            not allowed
            or re.search(
                r"\bregular (?:customer|rate|citizen|depositor)\b|सामान्य ग्राहक|नियमित ग्राहक",
                words,
            )
            and not re.search(r"senior|वरिष्ठ", words)
        ):
            return "senior", allowed
        if len(allowed) == 1:
            r = allowed[0]
            unit = "%" if r["unit"] == "%" else "money"
            amounts = {v for v, u in prices if u == unit}
            # A monthly cell cannot establish an annualised claim.
            if re.search(r"per month|monthly", quote, re.IGNORECASE) and re.search(
                r"annual|saalana|yearly|सालाना", words
            ):
                amounts = set()
            if len(amounts) == 1 and Decimal(str(r["value"])) not in amounts:
                return "senior" if senior else "table", allowed
            if senior and amounts and Decimal(str(r["value"])) not in amounts:
                return "senior", allowed
    if missing:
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
    followup = public_followup(caller, prior)
    diag = {
        "stage": "grounding",
        "kb_hash": DIGEST,
        "tier": "probe",
        "writer_gaps": [],
        "public_followup": followup,
        "status": "error",
        "rejections": [],
        "rejected_claims": [],
        "mismatches": 0,
        "retries": 0,
        "drops": 0,
    }
    data = {
        "mode": "CACHE",
        "deadline": monotonic() + 6.8,
        "planning": True,
        "followup": followup,
        "conditions": condition_state([q for q, _ in prior] + [caller]),
        "caller": caller,
        "history": prior,
        "reply_language": LANG[lang],
    }

    def validate(c, question, context):
        rule, rows = check(c, question, context, caller=caller)
        if rule:
            reason = {
                "quote": "quote absent from passage",
                "number": "unsupported quantity",
                "table": "value differs from selected row",
                "senior": "senior rate required",
            }[rule]
            diag["rejections"].append(rule)
            diag["rejected_claims"].append(
                {"claim": c["say"], "quote": c["quote"], "rule": rule, "reason": reason}
            )
        return rule, rows

    def request():
        mark("writer_start")
        instruction = prefix()
        if "correction" in data:
            # Corrections may only replace rejected claims from these cells.
            # Avoid retransmitting the entire corpus within the short repair budget.
            allowed_ids = dict.fromkeys(
                r["passage_id"] for group in repairs.values() for r in group
            )
            instruction = SYSTEM + "\n".join(
                f"[{pid}] {' > '.join(approved_passages()[pid].get('section') or [])} :: {approved_passages()[pid]['text']}"
                for pid in allowed_ids
            )
        draft = complete(model, "writer", instruction, data, schema, 1800)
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
                reason, rows = validate(
                    c, caller if len(parts) == 1 else p["question"], context
                )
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
                        {
                            "part": i + 1,
                            "claim": j + 1,
                            "rows": rows,
                            "question": parts[i]["question"],
                            "rejected": parts[i]["claims"][j]["say"],
                        }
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
                    reason, _ = validate(
                        c, caller if len(parts) == 1 else parts[i]["question"], context
                    )
                    if not reason and any(
                        r["passage_id"] == c["passage_id"] for r in allowed
                    ):
                        parts[i]["claims"][j] = c
                        valid[i, j] = True
                diag["drops"] += int(not valid[i, j])
        result = []

        def ask(question):
            if not any(r.reply and r.reply.kind == "clarify" for r in result):
                result.append(part(question, "public", clarify(lang, followup)))

        for i, p in enumerate(parts):
            question = p["question"].strip().casefold() or caller
            kind = p.get("type")
            if kind in {"personal", "action"}:
                name = p.get("intent", p.get("personal_field", ""))
                if kind == "personal" and (
                    public_scope(question) or len(parts) == 1 and public_scope(caller)
                ):
                    ask(question)
                    continue
                if kind == "personal":
                    field = READS.get(
                        name, name if name in READS.values() else "unavailable"
                    )
                    if field == "unavailable":
                        ask(question)
                    else:
                        result.append(part(question, kind, None, field))
                elif name in ACTIONS:
                    result.append(part(question, kind, None, name))
                else:
                    ask(question)
                continue
            sources = {}
            lines = []
            for j, c in enumerate(p.get("claims", [])):
                if valid[i, j]:
                    pid = c["passage_id"]
                    sources[pid] = approved_passages()[pid]
                    line = re.sub(
                        r"^(?:(?:yes|haan|han|ji|हाँ|हां|जी)(?=\s|[,!.।:—-]|$)[\s,!.।:—-]*)+",
                        "",
                        c["say"].strip(),
                        flags=re.IGNORECASE,
                    )
                    if line:
                        lines.append(line)
            status = p.get("status", p.get("type"))
            if status == "clarify" and p.get("clarify"):
                if any(r.reply and r.reply.kind == "clarify" for r in result):
                    continue
                lines.append(re.split(r"(?<=[?？])", p["clarify"], maxsplit=1)[0])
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
            if status == "not_in_kb":
                target = resolve_team(question, prior, p.get("team"))
                if followup or target == "General":
                    ask(question)
                else:
                    diag["writer_gaps"].append(target)
                    result.append(part(question, "not_in_kb", offer(lang, target)))
            elif not text or any(k == i and not valid[k, j] for k, j in repairs):
                # A transport or checking failure is not evidence of a KB gap.
                ask(question)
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
        reply = clarify(lang, followup)
        if history is not None and caller:
            history.append((caller, reply.text))
            del history[:-12]
        return [part(q, "public", reply)]
    finally:
        mark("grounding_end")
        model.samples.append(diag)
