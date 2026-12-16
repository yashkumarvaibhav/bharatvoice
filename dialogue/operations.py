"""Caller-owned public operations. A row ID is never an alternative identifier."""

import re
from dataclasses import dataclass
from enum import StrEnum


class Operation(StrEnum):
    SET = "SET"
    RETAIN = "RETAIN"
    REPLACE = "REPLACE"
    ADD = "ADD"
    SUBTRACT = "SUBTRACT"
    COMPARE = "COMPARE"
    RETURN = "RETURN_TO_PREVIOUS"
    CLEAR = "CLEAR"


class Status(StrEnum):
    CHANGED = "changed"
    RETAINED = "retained"
    INHERITED = "inherited"
    UNCERTAIN = "uncertain"
    OBSOLETE = "obsolete"


@dataclass(frozen=True)
class Alternative:
    position: int
    conditions: dict
    status: dict
    evidence: dict

    def confirmed(self):
        return {
            k: v
            for k, v in self.conditions.items()
            if self.status[k] not in (Status.UNCERTAIN, Status.OBSOLETE)
        }


@dataclass(frozen=True)
class Request:
    operation: Operation
    shared: dict
    alternatives: tuple[Alternative, ...]
    axes: tuple[str, ...]

    def projection(self):
        return {
            "operation": self.operation,
            "shared": self.shared,
            "alternatives": [
                {
                    "position": a.position,
                    "conditions": a.confirmed(),
                    "status": a.status,
                    "evidence": a.evidence,
                }
                for a in self.alternatives
            ],
        }


KEEP = re.compile(
    r"(?<![\wऀ-ॣ])(?:same|unchanged|retain|wahi|wohi|usi|वही|उसी|समान)(?![\wऀ-ॣ])"
)
CLEAR = re.compile(
    r"^(?:start over|clear(?: everything)?|reset|forget (?:it|that|everything)|फिर से शुरू|नए सिरे से)[.! ]*$"
)
BACK = re.compile(
    r"\b(?:go back|return to|previous (?:one|option)|pehle wala)\b|पहले वाला|वापस"
)
AXES = (
    "variants",
    "channel",
    "direction",
    "size",
    "location_category",
    "residency",
    "currency",
    "customer_category",
    "callable",
    "vehicle",
    "loan_product",
    "occurrence",
    "amount",
    "tenure",
)


def reference(q, saved, previous):
    """Resolve ordinals against the last complete ordered set, even after a subset."""
    if not saved:
        return {}
    indices = []
    if re.search(r"first (?:two|2)|pehle (?:do|2)|पहले दो", q):
        indices = [0, 1]
    elif (
        re.search(r"\b(?:other (?:one|option|card)|dusra|doosra)\b|दूसर[ाीे]", q)
        and len(saved.alternatives) == 2
    ):
        different = [
            i
            for i, a in enumerate(saved.alternatives)
            if any(a.conditions.get(k) != previous.get(k) for k in saved.axes)
        ]
        if len(different) == 1:
            indices = different
    elif re.search(r"\ball three\b|\bteeno\b|तीनों", q) and len(saved.alternatives) != 3:
        return {}
    elif re.search(r"\b(?:both|all three|dono|teeno)\b|दोनों|तीनों", q):
        indices = list(range(len(saved.alternatives)))
    else:
        for i, word in enumerate(
            ("first|pehla|पहला", "second|doosra|दूसरा", "third|teesra|तीसरा")
        ):
            if re.search(r"(?:" + word + r") (?:one|option|card|wala|वाला|विकल्प)", q):
                indices = [i]
    if not indices or max(indices) >= len(saved.alternatives):
        return {}
    return {
        k: [saved.alternatives[i].conditions[k][0] for i in indices] for k in saved.axes
    }


HEDGE = re.compile(
    r"(?<![\wऀ-ॣ])(?:maybe|perhaps|probably|not sure|unsure|i guess|i think|shayad|शायद|पक्का नहीं)(?![\wऀ-ॣ])"
)
REFERENCES = {
    "tenure": r"tenure|term|duration|अवधि",
    "amount": r"amount|principal|रकम|राशि|rakam",
    "variants": r"variant|card|account|version|कार्ड",
    "customer_category": r"category|श्रेणी",
    "location_category": r"category|श्रेणी|branch",
    "residency": r"residency|residence",
    "callable": r"withdrawal|निकासी|option",
    "direction": r"direction|दिशा",
}


def resolve(
    previous, frame, current, q, operation=None, *, prior=None, turn=1, uncertain=()
):

    values = {k: v for k, v in frame.items() if k in AXES or k in ("products", "age")}
    status = {k: Status.OBSOLETE for k in previous.keys() - values.keys() if k in AXES}
    retained = KEEP.search(q)
    references = {
        k
        for k, pattern in REFERENCES.items()
        if re.search(r"(?<![\wऀ-ॣ])(?:" + pattern + r")(?![\wऀ-ॣ])", q)
    }
    evidence = {}
    for k, v in values.items():
        old = prior.alternatives[0].evidence.get(k) if prior else None
        changed = k in current or previous.get(k) != v
        retained_field = retained and (not references or k in references)
        relative = (
            operation in (Operation.ADD, Operation.SUBTRACT)
            and k in {"amount", "tenure"}
            and previous.get(k) != v
        )
        dependent = (
            not changed
            or relative
            or operation == Operation.RETURN
            and k not in current
        )
        weak = (
            k in uncertain
            or changed
            and HEDGE.search(q)
            and k != "products"
            or dependent
            and (not old or old["confidence"] != "confirmed")
        )
        if weak:
            status[k] = Status.UNCERTAIN
        elif changed:
            status[k] = Status.CHANGED
        elif retained_field:
            status[k] = Status.RETAINED
        else:
            status[k] = Status.INHERITED
        evidence[k] = {
            "turn": turn if changed else old["turn"] if old else None,
            "confidence": "uncertain" if weak else "confirmed",
        }
        if relative and old:
            evidence[k]["base_turn"] = old["turn"]
        if retained_field and not changed:
            evidence[k]["retained_turn"] = turn
    axes = tuple(k for k in AXES if len(values.get(k, [])) > 1)
    n = max((len(values[k]) for k in axes), default=1)
    # Never form the cartesian product of two incomplete lists.
    if any(len(values[k]) != n for k in axes):
        axes = ()
        n = 1
    shared = {k: v for k, v in values.items() if k not in axes}
    alternatives = tuple(
        Alternative(
            i + 1, shared | {k: [values[k][i]] for k in axes}, status.copy(), evidence
        )
        for i in range(n)
    )
    if not operation:
        if axes:
            operation = Operation.COMPARE
        elif not previous:
            operation = Operation.SET
        elif (not current or retained) and all(
            previous.get(k) == v for k, v in values.items()
        ):
            operation = Operation.RETAIN
        else:
            operation = Operation.REPLACE
    return Request(
        operation,
        {k: v for k, v in shared.items() if status[k] != Status.UNCERTAIN},
        alternatives,
        axes,
    )
