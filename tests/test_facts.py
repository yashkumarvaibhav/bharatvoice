from dialogue.answers import approved_passages
from kb.facts import table, validate


def test_fact_bindings_are_literal():
    rows = table()
    assert rows
    for row in rows:
        p = approved_passages()[row["id"]]
        assert validate(row, p) is None
    for field in ("value", "quote", "attribute", "variant", "product", "unit", "date"):
        assert validate(row | {field: "not in this document"}, p)
    assert validate(row | {"conditions": {"age": "999 years"}}, p)
