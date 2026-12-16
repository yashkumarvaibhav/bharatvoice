"""Closed public planning wire. No authority to read data, write or route a call."""

from functools import cache
from typing import Literal

from pydantic import StrictBool, StrictInt

from app.contracts import Closed
from dialogue.planner import ACTIONS, READS
from dialogue.queries import FACTS, PRODUCTS, Invalid, Period, fields
from dialogue.teams import TOPICS

Keys = Literal[*sorted(set().union(*(fields(f) for f in PRODUCTS)))]


class Change(Closed):
    add: StrictInt | Period


class Combined(Closed):
    base: StrictInt | Period
    increment: StrictInt | Period


class Repeat(Closed):
    identical: StrictInt


class Condition(Closed):
    name: Keys
    value: StrictInt | StrictBool | str | Period | Change | Combined | Repeat
    evidence: str


class Reset(Closed):
    name: Keys | Literal["*"]
    evidence: str


class Option(Closed):
    ref: str
    fields: list[Condition]


class Lookup(Closed):
    family: Literal[*PRODUCTS]
    fact: Literal[*sorted(set.union(*FACTS.values()))]
    operation: Literal["new", "compare", "revise", "retain", "return_to_previous"]
    ref: str
    shared: list[Condition]
    alternatives: list[Option]
    reset: list[Reset]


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


def normalize(part):
    """Lower a strict public part to the same interpreter as recorded proposals."""
    p = Public.model_validate(part).model_dump()
    a = p.pop("answer")
    if "claims" in a:
        return p | a
    a["shared"] = pairs(a["shared"])
    a["reset"] = pairs(a["reset"], True)
    for m in a["alternatives"]:
        m["fields"] = pairs(m["fields"])
    return p | {"query": a}
