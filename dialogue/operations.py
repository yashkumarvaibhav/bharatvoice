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


def resolve(previous, frame, current, q, operation=None):
    values = {k: v for k, v in frame.items() if k in AXES or k in ("products", "age")}
    status = {k: Status.OBSOLETE for k in previous.keys() - values.keys() if k in AXES}
    retained = KEEP.search(q)
    for k, v in values.items():
        if k in current or previous.get(k) != v:
            status[k] = Status.CHANGED
        elif retained:
            status[k] = Status.RETAINED
        elif re.search(r"\b(?:alternative|another|different|other)\b", q):
            status[k] = Status.UNCERTAIN
        else:
            status[k] = Status.INHERITED
    axes = tuple(k for k in AXES if len(values.get(k, [])) > 1)
    n = max((len(values[k]) for k in axes), default=1)
    # Never form the cartesian product of two incomplete lists.
    if any(len(values[k]) != n for k in axes):
        axes = ()
        n = 1
    shared = {k: v for k, v in values.items() if k not in axes}
    alternatives = tuple(
        Alternative(i + 1, shared | {k: [values[k][i]] for k in axes}, status.copy())
        for i in range(n)
    )
    if not operation:
        if axes:
            operation = Operation.COMPARE
        elif not previous:
            operation = Operation.SET
        elif (
            not current
            or retained
            and all(previous.get(k) == v for k, v in values.items())
        ):
            operation = Operation.RETAIN
        else:
            operation = Operation.REPLACE
    return Request(operation, shared, alternatives, axes)
