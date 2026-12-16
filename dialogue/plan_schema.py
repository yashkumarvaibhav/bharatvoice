"""Closed public planning wire. No authority to read data, write or route a call."""

from functools import cache
from typing import Literal

from pydantic import StrictBool, StrictInt

from app.contracts import Closed
from dialogue.planner import ACTIONS, READS
from dialogue.queries import FACTS, PRODUCTS, Invalid, Period, domains, fields
from dialogue.teams import TOPICS

Keys = Literal[*sorted(set().union(*(fields(f) for f in PRODUCTS)))]


class Change(Closed):
    add: StrictInt | Period


class Combined(Closed):
    base: StrictInt | Period
    increment: StrictInt | Period


class Repeat(Closed):
    identical: StrictInt


Labels = Literal[
    "all",
    "uncertain",
    "missing",
    *sorted(
        {
            v
            for f in PRODUCTS
            for vals in domains(f).values()
            for v in vals
            if isinstance(v, str)
        }
    ),
]


class Condition(Closed):
    name: Keys
    value: StrictInt | StrictBool | Labels | Period | Change | Combined | Repeat
    evidence: str


class Reset(Closed):
    name: Keys | Literal["*"]
    evidence: str


class New(Closed):
    new: list[Condition]


class Revise(Closed):
    revise: str
    changes: list[Condition]


class Retain(Closed):
    retain: str


class Previous(Closed):
    return_to_previous: str


class Restart(Closed):
    reset: list[Reset]
    fields: list[Condition]


class Compare(Closed):
    compare: list[New | Revise | Retain | Previous]


class Lookup(Closed):
    family: Literal[*PRODUCTS]
    fact: Literal[*sorted(set.union(*FACTS.values()))]
    request: New | Revise | Retain | Previous | Restart | Compare


class Cell(Closed):
    row_id: str


class Passage(Closed):
    passage_id: str
    quote: str
    say: str


class Evidence(Closed):
    claims: list[Cell | Passage]
    operation: Literal["", "sum", "difference"]
    scope: Literal[
        "specific",
        "options",
        "occurrence",
        "variant",
        "direction",
        "location_category",
        "vehicle",
        "period",
        "rate_type",
    ]


class Public(Closed):
    type: Literal["public"]
    question: str
    answer: Lookup | Evidence


class Personal(Closed):
    type: Literal["personal"]
    question: str
    intent: Literal[*READS]


class Action(Closed):
    type: Literal["action"]
    question: str
    intent: Literal[*ACTIONS]


class Gap(Closed):
    type: Literal["not_in_kb"]
    question: str
    topic: Literal[*TOPICS]


class Clarify(Closed):
    type: Literal["clarify"]
    question: str
    clarify: str
    options: list[str]


class Plan(Closed):
    parts: list[Public | Personal | Action | Gap | Clarify]


@cache
def response_format():
    schema = Plan.model_json_schema()

    def simplify(node):
        if isinstance(node, dict):
            node.pop("title", None)
            for v in node.values():
                simplify(v)
        elif isinstance(node, list):
            for v in node:
                simplify(v)

    simplify(schema)
    return {
        "type": "json_schema",
        "json_schema": {"name": "voice_plan", "strict": True, "schema": schema},
    }


def pairs(items, reset=False):
    result = {}
    for item in items:
        name = item["name"]
        if name in result:
            raise Invalid("fact")
        if reset:
            result[name] = item["evidence"]
        else:
            v = item["value"]
            result[name] = v if v in ("uncertain", "missing") else [v, item["evidence"]]
    return result


def operand(request):
    if "new" in request:
        return {"fields": pairs(request["new"])}
    if "reset" in request:
        return {"fields": pairs(request["fields"])}
    op = next(k for k in ("revise", "retain", "return_to_previous") if k in request)
    if not request[op]:
        raise Invalid("reference")
    return {
        "ref": request[op],
        "retain": ["*"],
        "fields": pairs(request.get("changes", [])),
    }


def normalize(part):
    """Each shape carries only its own fields. New items cannot name a prior query."""
    p = Public.model_validate(part).model_dump()
    a = p.pop("answer")
    if "claims" in a:
        return p | a
    request = a.pop("request")
    if "compare" in request:
        a.update(
            operation="compare", alternatives=[operand(m) for m in request["compare"]]
        )
    else:
        item = operand(request)
        a["shared"] = item.pop("fields")
        a.update(item)
        if "reset" in request:
            a.update(operation="new", reset=pairs(request["reset"], True))
        else:
            a["operation"] = next(iter(request))
    return p | {"query": a}
