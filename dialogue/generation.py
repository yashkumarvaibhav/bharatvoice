"""Single-call composition over all packed public passages."""

from dialogue import budget
from dialogue.answers import approved
from dialogue.claims import clarify, compose
from dialogue.conditions import category, senior_rule
from dialogue.grounding import Rejected
from dialogue.writer import ANSWER, WRITE, completion
from kb.facets import age, tenures
from kb.hybrid import embed
from kb.pack import evidence, pack
from kb.retrieve import UNSAFE, retrieve, terms
from voice.timing import mark


def generate(model, question, language, diagnostic=None):
    if diagnostic is None:
        diagnostic = {}
    if not approved() or not question or len(question) > 600 or UNSAFE.search(question):
        raise Rejected("unsafe")
    mark("retrieval")
    vector = None
    if getattr(model, "semantic", False):
        if model.client is None:
            model.connect()
        try:
            vector = embed(model.client, [question])[0]
        except budget.Limit:
            raise
        except Exception:  # noqa: BLE001 - no raw provider errors
            diagnostic["embedding"] = "unavailable"
        mark("embedding_end")
    ranked = retrieve(question, limit=35, vector=vector)
    diagnostic["ranked"] = [p["id"] for p in ranked]
    mark("packing")
    candidates = pack(question, ranked)
    context = []
    if terms(question) & {"fd", "rd", "deposit"}:
        if age(question) is not None:
            _, definition = senior_rule()
            if definition not in candidates:
                candidates.append(definition)
        context.extend(sorted(category(question)))
        if tenures(question):
            context.append("tenure lookup in months: " + str(tenures(question)))
    diagnostic["packed"] = [p["id"] for p in candidates]
    if prompt := clarify(question, language, candidates):
        return prompt
    if not candidates:
        raise Rejected("weak")
    rows = [evidence(p) for p in candidates]
    diagnostic["shown"] = [r[0] for r in rows]
    mark("writer_start")
    output = completion(
        model,
        "writer",
        WRITE,
        {
            "question": question,
            "language": language,
            "rows": rows,
            "context": ", ".join(context),
        },
        ANSWER,
        850,
    )
    mark("checker")
    return compose(question, language, candidates, output, diagnostic)


def product_reply(model, question, language):
    diagnostic = {"stage": "grounding"}
    try:
        reply = generate(model, question, language, diagnostic)
        diagnostic["status"] = "accepted"
        return reply
    except budget.Limit:
        diagnostic["status"] = "limit"
        raise
    except Rejected as exc:
        diagnostic["status"] = str(exc)
    except Exception:  # noqa: BLE001 - never expose diagnostic payloads
        diagnostic["status"] = "error"
    finally:
        mark("grounding_end")
        model.samples.append(diagnostic)
    return None
