"""Offline oracle for the SIMULATED 07k executor. No language interpretation."""

import json
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from itertools import product

from dialogue.queries import Book
from dialogue.query_executor import run as execute_query
from kb.rate_table import publication


def query(family, fact, **values):
    return {
        "family": family,
        "operation": "new",
        "fact": fact,
        "shared": {key: [v, "fixture"] for key, v in values.items()},
    }


def run(book, raw, caller, lang, **kw):
    """Give generated executor inputs literal spans. Real utterances pass through."""
    if caller == "fixture":
        raw = deepcopy(raw)
        for fields in [
            raw.get("shared", {}),
            *(m.get("fields", {}) for m in raw.get("alternatives", [])),
        ]:
            for key, pair in fields.items():
                if not isinstance(pair, list) or len(pair) != 2 or pair[1] != "fixture":
                    continue
                v = pair[0]
                if key == "tenure":
                    pieces = [v["base"], v["increment"]] if "base" in v else [v]
                    words = " plus ".join(f"{p['value']} {p['unit']}" for p in pieces)
                elif key == "amount":
                    words = f"₹{v}"
                elif key == "quantity":
                    words = f"{v.get('identical') if isinstance(v, dict) else v} times"
                elif key == "age":
                    words = f"age {v}"
                else:
                    continue
                pair[1] = words
                caller += "; " + words
    return execute_query(book, raw, caller, lang, **kw)


def probes():
    table = publication()["rows"]
    deposits = [
        r for r in table if r["product"] in ("fd", "fcnr") and r["attribute"] == "rate"
    ]
    for r in deposits:
        src = r["conditions"]
        is_foreign = r["product"] == "fcnr"
        minimum = 500 if is_foreign else 1000
        base = {k: v for k, v in src.items() if not k.startswith(("amount", "tenure"))}
        if is_foreign:
            base["residency"] = "fcnr"
        days = src["tenure_min_days"]
        amount = src.get("amount_min", minimum)
        for k, v in list(src.items()) + [("amount_floor", minimum)]:
            if k.startswith(("amount", "tenure")):
                for offset in (-1, 0, 1):
                    a, t = (
                        (v + offset, days)
                        if k.startswith("amount")
                        else (amount, v + offset)
                    )
                    yield "fd_edges", base, a, t
    for residency, category, callable_, a, t in product(
        ["domestic", "nre", "nro"],
        ["regular", "senior"],
        [False, True],
        [999, 1000, 10000999, 10001000, 29999999, 30000000],
        [6, 7, 364, 365, 366, 1095, 1096, 3650, 3651],
    ):
        yield (
            "fd_columns",
            {
                "residency": residency,
                "customer_category": category,
                "callable": callable_,
            },
            a,
            t,
        )


def point(row):
    """A concrete member, using a valid principal even for unbounded slabs."""
    c = row["conditions"]
    member = {k: v for k, v in c.items() if not k.startswith(("amount", "tenure"))}
    if row["product"] == "transfer":
        member.setdefault("direction", "outward")
        member["amount"] = c.get("amount_min", 6000)
    if row["product"] in ("fd", "fcnr"):
        member.setdefault("residency", "fcnr")
        member["tenure"] = {"value": c["tenure_min_days"], "unit": "day"}
        member["amount"] = c.get("amount_min", 2000)
    return member


def paired(table, totals):
    """Compare each cell to its next sibling, revise the first and return to it."""
    for product_name in ("fd", "fcnr", "locker", "transfer"):
        family = "deposit" if product_name in ("fd", "fcnr") else product_name
        group = [
            r
            for r in table
            if r["product"] == product_name
            and r["attribute"] in ("fee", "rent", "rate")
        ]
        for a, b in zip(group, group[1:] + group[:1], strict=True):
            first, second = point(a), point(b)
            common = {k: v for k, v in first.items() if second.get(k) == v}
            q = query(family, "difference", **common)
            alternatives = [
                {"fields": {k: [v, "fixture"] for k, v in m.items() if k not in common}}
                for m in (first, second)
            ]
            q.update(operation="compare", alternatives=alternatives)
            book = Book()
            out = run(book, q, "fixture", "en")
            assert out.rows == (a["id"], b["id"]), (q, out)
            delta = abs(Decimal(str(a["value"])) - Decimal(str(b["value"])))
            label = format(delta.normalize(), "f")
            assert (
                label + " percentage point"
                if family == "deposit"
                else "₹" + label + "."
            ) in out.conclusion
            totals["comparisons"] += 1
            follow = {
                "family": family,
                "fact": a["attribute"],
                "ref": family + "_1.1",
                "retain": ["*"],
            }
            revision = follow | {
                "operation": "revise",
                "shared": alternatives[1]["fields"],
            }
            assert run(book, revision, "fixture", "en").rows == (b["id"],)
            totals["revisions"] += 1
            for op in ("return_to_previous", "retain"):
                assert run(book, follow | {"operation": op}, "fixture", "en").rows == (
                    a["id"],
                )
                totals[op] += 1


def measure():
    table = publication()["rows"]
    selected = set()
    totals = Counter()

    def check(group, q, expected):
        result = run(Book(), q, "fixture", "en")
        assert result.reply.kind == "answer" and result.reply.citations, (q, result)
        assert result.rows == tuple(expected), (q, expected, result)
        if not expected:
            assert "no matching" in result.reply.text and "%" not in result.reply.text
        selected.update(expected)
        totals[group] += 1
        return result.reply.text

    for group, base, a, t in probes():
        foreign = base["residency"] == "fcnr"
        expected = []
        for r in table:
            if (
                r["product"] != ("fcnr" if foreign else "fd")
                or r["attribute"] != "rate"
            ):
                continue
            c = r["conditions"]
            if any(base[k] != v for k, v in c.items() if k in base):
                continue
            if c["tenure_min_days"] <= t <= c["tenure_max_days"] and c.get(
                "amount_min", 500 if foreign else 1000
            ) <= a <= c.get("amount_max", 10**12):
                expected.append(r["id"])
        q = query(
            "deposit", "rate", **base, tenure={"value": t, "unit": "day"}, amount=a
        )
        check(group, q, expected)
    for r in table:
        if r["product"] in ("fd", "fcnr") and r["attribute"] != "rate":
            fact = "tenure" if r["attribute"] == "tenure" else "minimum"
            check(
                "other_fd",
                query(
                    "deposit",
                    fact,
                    residency="domestic" if r["product"] == "fd" else "fcnr",
                ),
                [r["id"]],
            )
        if r["product"] == "locker":
            for n in [1, 3, 100]:
                line = check(
                    "rent",
                    query("locker", "total", **r["conditions"], quantity=n),
                    [r["id"]],
                )
                assert f"total is ₹{r['value'] * n}." in line
    for channel, direction, amount, count in product(
        ["imps", "neft", "rtgs"],
        ["inward", "outward"],
        [9999, 10000, 10001, 10002, 99999, 100000, 100001, 100002],
        [1, 2, 7, 100],
    ):
        expected = []
        for r in table:
            c = r["conditions"]
            if (
                r["product"] == "transfer"
                and c["channel"] == channel
                and c.get("direction", "outward") == direction
                and c.get("amount_min", 0) <= amount <= c.get("amount_max", 10**10)
            ):
                expected.append(r["id"])
                price = r["value"]
        line = check(
            "transfer",
            query(
                "transfer",
                "total",
                channel=channel,
                direction=direction,
                amount=amount,
                quantity=count,
            ),
            expected,
        )
        assert f"total is ₹{count * price:g}." in line
    paired(table, totals)
    assert selected == {
        r["id"] for r in table if r["product"] in ("fd", "fcnr", "locker", "transfer")
    }
    return {
        "bank": "SIMULATED",
        "counts": totals,
        "total": totals.total(),
        "distinct_rows": len(selected),
    }


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
