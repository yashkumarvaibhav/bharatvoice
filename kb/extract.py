"""Deterministic citations for the December UC3 package."""

import json
import re
from pathlib import Path

import pdfplumber
from docx import Document
from docx.table import Table

ROOT = Path(__file__).resolve().parents[1] / "data"
SOURCE = ROOT / "organiser/Knowledge Base"
OUTPUT = ROOT / "kb/passages.jsonl"
# All paragraphs use Normal style. Reviewed product boundaries (zero-based).
PRODUCTS = {
    "CASA+TD KB": (
        "casa",
        {
            0,
            50,
            100,
            156,
            213,
            272,
            346,
            401,
            452,
            502,
            550,
            617,
            667,
            733,
            825,
            878,
            941,
            1001,
        },
    ),
    "Assets_KB": ("assets", {0, 74, 154, 236, 292, 385, 424, 467, 540}),
    "MF HI LI 3IN1 KB": ("mf", {0, 100, 160, 221}),
}


def passage(key, file, path, text, page=None):
    return {
        "id": key,
        "source": file.name,
        "section": path,
        "page": page,
        "effective_date": "2026-04-23" if page else None,
        "text": text,
    }


def word(file):
    prefix, boundaries = PRODUCTS[file.stem]
    i = -1
    table = 0
    path = []
    for item in Document(file).iter_inner_content():
        if isinstance(item, Table):
            table += 1
            for j, row in enumerate(item.rows):
                cells = [" ".join(c.text.split()) for c in row.cells]
                if j == 0:
                    header = cells
                if any(cells):
                    text = " | ".join(
                        cells
                        if not j
                        else [f"{h} = {v}" for h, v in zip(header, cells)]
                    )
                    yield passage(f"{prefix}-t{table}-{j}", file, path, text)
            continue
        i += 1
        text = item.text.strip()
        if not text:
            continue
        if i in boundaries:
            path = [text]
        elif (
            i in (987, 991, 992, 1049)
            and prefix == "casa"
            or re.match(r"^\d+\. ", text)
            and item.runs[0].bold
        ):
            path = [path[0], text]
        elif (
            len(text) < 75
            and not text.endswith(".")
            and all(r.bold for r in item.runs if r.text.strip())
        ):
            path = path[
                : 2 if len(path) > 1 and re.match(r"^\d+\. ", path[1]) else 1
            ] + [text]
        yield passage(f"{prefix}-p{i}", file, path, text)


SECTIONS = {
    (1, 0): "Rates at a Quick Glance",
    (1, 1): "Domestic savings account / Rate and minimum balance / Urban | Core",
    (
        1,
        2,
    ): "Non resident savings and current accounts / Rate and minimum balance / Urban | Core",
    (2, 0): "Domestic fixed deposit FD interest rate",
    (3, 0): "NRE fixed deposit FD interest rate",
    (3, 1): "Loans / Rate of interest | Processing charges",
    (4, 0): "Loans / Rate of interest | Processing charges",
    (4, 1): "Locker annual rent / A | B | C | D",
    (5, 0): "Credit cards / Annual fees",
    (6, 0): "Debit cards",
    (7, 0): "Collection, transfers and cheque charges",
}


def pdf(file):
    with pdfplumber.open(file) as doc:
        for p in doc.pages:
            n = p.page_number
            for t, table in enumerate(p.extract_tables()):
                section = SECTIONS[n, t]
                for i, row in enumerate(table):
                    # Vertically merged loan terms verified against PDF cell bounds.
                    if (n, t) == (3, 1) and 6 <= i <= 13:
                        category = table[6 if i < 10 else 10][1]
                        section = f"Housing Loan/LAP / {category} / Rate of interest | Processing charges"
                        row = row[:4] + table[6][4:]
                    elif (n, t, i) == (3, 1, 14):
                        section = SECTIONS[n, t]
                    elif (n, t, i) == (4, 0, 2):
                        row = row[:3] + table[1][3:]
                    elif (n, t, i) == (4, 0, 18):
                        row = row[:3] + [table[17][3], row[4]]
                    elif n == 7 and 8 <= i <= 11:
                        section = "Cheque return charges / Outward | Inward"
                    elif n == 7 and i >= 13:
                        section = SECTIONS[n, t]
                    cells = [" ".join(x.split()) for x in row if x and x.strip()]
                    if not cells:
                        continue
                    if n == 2 and i == 19:
                        section = "NRO fixed deposit FD interest rate"
                    if (n, t, i) == (3, 0, 13):
                        section = "FCNR (B) / Rate of interest"
                    if n == 5 and i == 26:
                        section = "Credit cards / Other charges"
                    if n == 6 and i == 13:
                        section = "Drafts / TT / MT"
                    if n == 6 and i in (14, 18):
                        section = "Drafts / TT / MT / " + cells[0]
                    if n == 2 and 6 <= i <= 17:
                        section = "Domestic fixed deposit FD interest rate / Tenure | Callable below 3 crore regular | Senior citizen | Non-callable 1 crore 1 thousand to below 3 crore regular"
                    if (n == 2 and i >= 23) or (n == 3 and t == 0 and 3 <= i <= 11):
                        section = (
                            section.split(" / ")[0]
                            + " / Tenure | Regular below 3 crore | Non-callable regular 1 crore 1 thousand to below 3 crore"
                        )
                    if n == 3 and t == 0 and i >= 15:
                        section = "FCNR (B) / " + " | ".join(
                            x.replace("\n", " ") for x in table[14] if x
                        )
                    yield passage(
                        f"rates-{n}-{t}-{i}",
                        file,
                        section.split(" / "),
                        " | ".join(cells),
                        n,
                    )
            if n == 7:
                yield passage(
                    "rates-7-note",
                    file,
                    ["Terms"],
                    p.extract_text().splitlines()[-1],
                    7,
                )


def extract():
    for f in sorted(SOURCE.glob("*.docx")):
        yield from word(f)
    yield from pdf(next(SOURCE.glob("*.pdf")))


if __name__ == "__main__":
    OUTPUT.write_text(
        "".join(json.dumps(p, ensure_ascii=False) + "\n" for p in extract())
    )
