import json
import re
from collections import Counter
from pathlib import Path

import openpyxl
from docx import Document

from bank.seed import BOOK
from kb.extract import OUTPUT


def test_caller_turns():
    rows = list(
        map(
            json.loads, Path("tests/fixtures/test_cases.jsonl").read_text().splitlines()
        )
    )
    lines = [
        s.strip()
        for p in Document("data/organiser/Test Cases.docx").paragraphs
        for s in p.text.splitlines()
    ]
    assert [r["source_label"] + ": " + r["text"] for r in rows] == [
        s for s in lines if ": " in s and not s.startswith("Agent:")
    ]
    assert len({r["id"] for r in rows}) == 184
    assert Counter(r["language"] for r in rows) == {"en": 90, "hi": 90, "hinglish": 4}
    for lang in ("en", "hi"):
        assert Counter(
            r["group"]
            for r in rows
            if r["language"] == lang and r["id"].startswith("TC")
        ) == {f"TC{i}": n for i, n in enumerate([10, 10, 10, 12, 10, 12, 7, 8], 1)}
    fields = {
        k
        for sheet in openpyxl.load_workbook(BOOK, read_only=True).worksheets[1:]
        for k in next(sheet.values)
    }
    citations = {p["id"] for p in map(json.loads, OUTPUT.read_text().splitlines())}
    for r in rows:
        assert (
            r["intent"]
            and isinstance(r["entities"], dict)
            and r["expected_answer_source"]
        )
        assert r["journey"] in {"personal", "action", "transfer", "info"}
        assert r["needs_auth"] is (r["journey"] in ("personal", "action"))
        assert set(r["data_fields"]) <= fields | {"card_controls.block_state"}
        assert (
            set(
                re.findall(
                    r"(?:rates|assets|casa)-[a-z0-9-]+", r["expected_answer_source"]
                )
            )
            <= citations
        )


def test_requirement_coverage():
    spec = Path("docs/SPEC.md").read_text()
    trace = Path("docs/TRACEABILITY.md").read_text()
    expected = {
        f"{prefix}{n}"
        for prefix, count in {
            "T": 6,
            "M": 7,
            "J": 6,
            "E": 2,
            "G": 6,
            "D": 8,
            "TC": 8,
        }.items()
        for n in range(1, count + 1)
    }
    assert (
        set(re.findall(r"^(?:- \*\*|### )([A-Z]+\d+)", spec, re.MULTILINE)) == expected
    )
    rows = re.findall(r"^\| ([A-Z]+\d+) \| 0[1-8]", trace, re.MULTILINE)
    assert len(rows) == len(expected) and set(rows) == expected
