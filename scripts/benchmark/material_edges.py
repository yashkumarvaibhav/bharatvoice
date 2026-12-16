"""SIMULATED omitted-field oracle. No prompt, inference or sealed inputs."""

import json
from collections import Counter

from dialogue.queries import Book
from dialogue.query_executor import run
from kb.rate_table import publication
from scripts.benchmark.query_edges import point, query


def compatible(row, values):
    c = row["conditions"]
    for k, v in values.items():
        if k == "tenure":
            if not c["tenure_min_days"] <= v["value"] <= c["tenure_max_days"]:
                return False
        elif k == "amount":
            if not c.get("amount_min", 0) <= v <= c.get("amount_max", 10**12):
                return False
        elif k == "direction":
            if c.get(k, "outward") != v:
                return False
        elif k == "residency" and row["product"] == "fcnr":
            if v != "fcnr":
                return False
        elif c[k] != v:
            return False
    return True


def measure():
    checks = Counter()
    for product in ("fd", "fcnr", "locker", "transfer"):
        group = [
            r
            for r in publication()["rows"]
            if r["product"] == product and r["attribute"] in ("rate", "rent", "fee")
        ]
        family = "deposit" if product in ("fd", "fcnr") else product
        for row in group:
            m = point(row)
            fields = list(m)
            if family != "deposit":
                fields.append("quantity")
            for key in fields:
                partial = {k: v for k, v in m.items() if k != key}
                expected = [r for r in group if compatible(r, partial)]
                default = {
                    "residency": "domestic",
                    "callable": True,
                    "customer_category": "regular",
                }
                if product == "fd" and key in default:
                    expected = [
                        r for r in expected if r["conditions"][key] == default[key]
                    ]
                assert expected
                q = query(family, row["attribute"], **partial)
                outcome = run(Book(), q, "fixture", "en")
                text = outcome.reply.text
                prices = {r["value"] for r in expected}
                if len(prices) > 1:
                    assert outcome.field == key, (q, outcome)
                    assert text.count("?") == 1 and "%" not in text and "₹" not in text
                    checks[product + "_material"] += 1
                else:
                    assert not outcome.field and set(outcome.rows) == {
                        r["id"] for r in expected
                    }, (q, outcome)
                    assert {pid for r in expected for pid in r["source_passages"]} <= {
                        p["id"] for p in outcome.reply.citations
                    }
                    if product == "fd" and key in default:
                        assert (
                            "callable" if key == "callable" else default[key]
                        ) in text
                        checks[product + "_default"] += 1
                    else:
                        checks[product + "_invariant"] += 1
    return {"bank": "SIMULATED", "checks": checks, "total": checks.total()}


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
