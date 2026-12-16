"""Exhaustive SIMULATED publication checks. Expected sets use raw inclusive bounds."""

import json
import re
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from dialogue import bound
from kb.rate_table import key, select

BOUNDS = {
    "amount": ("amount_min", "amount_max"),
    "tenure": ("tenure_min_days", "tenure_max_days"),
}


def dimensions(row):
    result = dict(row["conditions"])
    if result.get("channel") == "imps":
        result.setdefault("direction", "outward")
    for low, high in BOUNDS.values():
        result.pop(low, None)
        result.pop(high, None)
    return result


def points(rows, minima):
    """Cross every numeric endpoint with the available columns, including gaps."""
    axes = defaultdict(set)
    for row in rows:
        for field, value in dimensions(row).items():
            axes[field].add(value)
        for axis, names in BOUNDS.items():
            for name in names:
                if name in row["conditions"]:
                    n = row["conditions"][name]
                    axes[axis].update((n - 1, n, n + 1))
    if rows[0]["product"] in minima and "tenure" in axes:
        n = minima[rows[0]["product"]]
        axes["amount"].update((n - 1, n, n + 1))
    for values in product(*(sorted(options) for options in axes.values())):
        yield dict(zip(axes, values, strict=True))


def covers(row, point, minima):
    c = row["conditions"]
    if "amount" in point and point["amount"] < minima.get(row["product"], 0):
        return False
    for name, (low, high) in BOUNDS.items():
        if name in point and (
            point[name] < c.get(low, 0) or point[name] > c.get(high, 10**15)
        ):
            return False
    return all(
        dimensions(row).get(k, v if k == "residency" else None) == v
        for k, v in point.items()
        if k not in BOUNDS
    )


def verify_speech(row):
    """Compare delivered English value against source text, allowing spoken units."""
    lines, ids, traces, prompt = bound.bind(
        {"row_id": row["id"]}, {}, "", "en", [], multiple=True
    )
    if bound.identity(row) in bound.contradictions():
        assert prompt and not (lines or traces or ids)
        return "withheld"
    assert not prompt and ids == row["source_passages"]
    assert [t["row"] for t in traces] == [row["id"]]
    (line,) = lines
    raw = row["display_text"].rstrip(".")
    if raw.casefold() in {"no fee", "free", "₹ 0"}:
        assert "There is no " in line
    elif raw.casefold() in {"lifetime free", "lifetime free card"}:
        assert "waived for life" in line
    else:
        value = re.sub(r"^Annual Card Membership Fee - ", "", raw)
        value = re.sub(
            r"^\((?:Annual|Monthly) Fee\)\s*[–-]\s*|^Rs\.(?=\d+ (per annum|monthly fee)$)",
            "₹",
            value,
            flags=re.IGNORECASE,
        )
        value = re.sub(r" (per annum|monthly fee)$", "", value)
        value = re.sub("/ *transaction", " per transaction", value)
        assert re.search(r"(?<![\d.])" + re.escape(value) + r"(?!\d|\.\d)", line), (
            row["id"],
            value,
            line,
        )
    if row["family"] == "deposit" and row["attribute"] == "rate":
        assert f" {raw} per annum " in line
        for name in ("residency", "customer_category", "callable", "currency"):
            if name in row["conditions"]:
                value = row["conditions"][name]
                if name == "callable":
                    value = "callable" if value else "non-callable"
                assert value in line.lower().split()
    if row["family"] == "loan" and "tenure" in row["condition_sources"]:
        assert row["condition_sources"]["tenure"] in line
    if row["product"] == "transfer":
        assert dimensions(row)["direction"].title() in line
    return "rendered"


def run():
    from unittest.mock import patch

    from dialogue.answers import approved

    assert approved()
    with patch("kb.rate_table.approved", lambda: True):
        return exercise()


def exercise():
    rows = json.loads(Path("data/kb/rate_table.json").read_bytes())["rows"]
    groups = defaultdict(list)
    counts = Counter()
    minima = {
        r["product"]: r["value"]
        for r in rows
        if r["attribute"] == "minimum deposit" and r["product"] in {"fd", "fcnr"}
    }
    for row in rows:
        identity = (
            row["family"],
            key(row["product"]),
            row["attribute"],
            key(row["variant"]),
        )
        groups[identity].append(row)
        counts[verify_speech(row)] += 1
    for (family, name, attr, variant), group in groups.items():
        for point in points(group, minima):
            case = dict(
                family=family, product=name, attribute=attr, variant=variant, **point
            )
            expected = [r for r in group if covers(r, point, minima)]
            if "tenure" in point:
                expected = [r for r in expected if "tenure" in r["condition_sources"]]

            # Same published terms may have more than one source.
            def signature(r):
                return (
                    key(r["variant"]),
                    r["value"],
                    r["unit"],
                    tuple(sorted(r["conditions"].items())),
                )

            eligible = {signature(r) for r in expected}
            actual = select(case)
            assert {signature(r) for r in actual} == eligible, (
                case,
                [r["id"] for r in expected],
                [r["id"] for r in actual],
            )
            assert len(actual) == len(eligible)
            assert all(r in expected for r in actual)
            if (
                len(actual) == 1
                and name in {"fd", "fcnr", "transfer"}
                and "amount" in point
            ):
                # Challenge the live repair path with an incompatible sibling.
                wrong = next((r for r in group if r not in expected), None)
                if wrong:
                    frame = {k: [v] for k, v in point.items()}
                    chosen, corrected, prompt = bound.direct(
                        wrong, frame, frame, "", "en", False, []
                    )
                    assert corrected and chosen == actual and not prompt, (
                        case,
                        chosen,
                        actual,
                    )
                    counts["corrections"] += 1
            counts["selection"] += 1
            counts["matches" if actual else "outside"] += 1
    return dict(counts, total=counts["selection"] + len(rows))


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
