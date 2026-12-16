"""Build the SIMULATED public tariff catalogue from the approved publication only."""

import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from dialogue.answers import DIGEST
from kb.rate_slots import amount, duration

BASE = ROOT / "data/kb"
REPORT = ROOT / "bench/results-07d/coverage.md"


def split(text):
    return [cell.strip() for cell in text.split("|")]


def numeric_value(cell):
    # Preserve compound bases, caps, waivers and taxes in display_text.
    if re.match(r"(?i)^(?:nil|zero|no fee|free|lifetime free)", cell):
        return 0, "INR"
    if re.search(
        r"contact your branch|Not allowed|tenure from|Loan amount Rs",
        cell,
        re.IGNORECASE,
    ):
        return cell, "text"
    if pct := re.search(r"(\d+(?:\.\d+)?)\s*%", cell):
        return float(pct[1]), "%"
    m = re.search(r"([\d,]+(?:\.\d+)?)\s*(%|lakh|crore|units|K)?", cell, re.IGNORECASE)
    if not m or not m[1].strip(","):
        return cell, "text"
    scale = (m[2] or "").lower()
    if scale == "%":
        return float(m[1]), "%"
    if scale == "units":
        return int(m[1]), "currency units"
    value = float(m[1].replace(",", "")) * {
        "lakh": 100000,
        "crore": 10000000,
        "k": 1000,
    }.get(scale, 1)
    return int(value) if value.is_integer() else value, "INR"


def bounds(text):
    band = text.lower().replace("yrs", "years")
    if "& above but <" in band:
        a, b = band.split("& above but <")
        return duration(a), duration(b) - 1
    if " to " in band and "up to" not in band:
        a, b = band.split(" to ")
        return duration(a), duration(b.removeprefix("less than ")) - int(
            "less than" in b
        )
    if "more than" in band:
        fields = band.removeprefix("more than ").split(" & up to ")
        return duration(fields[0]) + 1, duration(fields[1]) if len(fields) > 1 else None
    if band.startswith("up to "):
        return None, duration(band[6:])
    value = duration(band.replace("(maximum)", ""))
    return value, value


def conditions(raw):
    """Reproduce normalized conditions from literal source evidence."""
    out = {}
    for key, text in raw.items():
        if key == "tenure":
            lo, hi = bounds(text)
            if lo is not None:
                out["tenure_min_days"] = lo
            if hi is not None:
                out["tenure_max_days"] = hi
        elif key in {"amount_min", "amount_max", "amount_above", "amount_below"}:
            n = amount(text)
            if key == "amount_below":
                out["amount_max"] = n - 1
            elif key == "amount_above":
                out["amount_min"] = n + 1
            else:
                out[key] = n
        elif key == "callable":
            out[key] = "non" not in text.lower()
        elif key == "customer_category":
            out[key] = "senior" if "senior" in text.lower() else "regular"
        elif key == "occurrence":
            out[key] = "first" if "1st" in text else "later"
        else:
            out[key] = text.casefold()
    return out


def validate(row, passages):
    sources = [passages[x] for x in row["source_passages"]]
    if not row["display_text"] or not any(
        row["display_text"] in p["text"] for p in sources
    ):
        raise ValueError(("cell", row["id"]))
    evidence = [s for p in sources for s in [p["text"], *p["section"]]]
    for key, label in row["condition_sources"].items():
        if not label or not any(label in s for s in evidence):
            raise ValueError(("condition", row["id"], key, label))
    if row["conditions"] != conditions(row["condition_sources"]):
        raise ValueError(("normalized conditions", row["id"]))
    if (row["value"], row["unit"]) != numeric_value(row["display_text"]):
        raise ValueError(("value", row["id"]))
    if row["effective_date"] != sources[0]["effective_date"]:
        raise ValueError("date")


def identity(row):
    return tuple(
        row[k].casefold() for k in ("family", "product", "variant", "attribute")
    ) + (json.dumps(row["conditions"], sort_keys=True),)


def conflicts(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[identity(row)].append(row)
    return [
        group
        for group in groups.values()
        if len({(r["value"], r["unit"]) for r in group}) > 1
    ]


def compile_rows(passages):
    rows = []
    counts = Counter()
    for pid, p in passages.items():
        text = p["text"]
        path = p["section"]
        cells = split(text)

        def add(
            family, product, variant, attribute, cell, refs=(), *, pid=pid, p=p, **raw
        ):
            counts[pid] += 1
            value, unit = numeric_value(cell)
            row = {
                "id": f"{pid}:{counts[pid]}",
                "family": family,
                "product": product,
                "variant": "Royale Savings"
                if variant == "Savings Royale"
                else variant.rstrip("."),
                "attribute": attribute,
                "conditions": conditions(raw),
                "condition_sources": raw,
                "value": value,
                "unit": unit,
                "display_text": cell,
                "effective_date": p["effective_date"],
                "source_passages": [pid, *refs],
            }
            validate(row, passages)
            rows.append(row)

        if not pid.startswith("rates-"):
            docx(p, add)
            continue
        if cells[-1] in {"Credit Cards", "Debit Cards", "Drafts / TT / MT"}:
            continue
        header = split(path[-1])
        if path[-1].startswith("Tenure |"):
            region = path[0].split()[0]
            ref = {
                "Domestic": "rates-2-0-2",
                "NRO": "rates-2-0-20",
                "NRE": "rates-3-0-0",
            }[region]
            for label, rate in zip(header[1:], cells[1:], strict=True):
                if rate == "-":
                    continue
                non = "Non-callable" in label
                raw = {
                    "residency": region,
                    "tenure": cells[0],
                    "customer_category": "Senior citizen"
                    if "Senior" in label
                    else "regular",
                    "callable": "Non-callable" if non else header[1],
                    "amount_below": "3 crore",
                }
                if non:
                    raw["amount_min"] = "1 crore 1 thousand"
                add("deposit", "fd", "", "rate", rate, [ref], **raw)
        elif path[0] == "FCNR (B)" and len(cells) == 6:
            currency = re.search("[A-Z]{3}", cells[0])[0]
            extra = {}
            if currency == "USD":
                extra = {
                    "amount_below" if cells[0].startswith("<") else "amount_min": cells[
                        0
                    ].split()[-1]
                }
            for label, rate in zip(header, cells[1:], strict=True):
                add(
                    "deposit",
                    "fcnr",
                    "",
                    "rate",
                    rate,
                    ["rates-3-0-14"],
                    currency=currency,
                    tenure=label,
                    **extra,
                )
        elif path[-1] == "Urban | Core" and (
            cells[-1] == "Nil" or re.match(r"\d", cells[-1])
        ):
            nr = path[0].startswith("Non resident")
            variants = (
                [
                    cells[0]
                    .replace("(NRE+NRO) ", "")
                    .replace("SavingsAccount", "Savings")
                ]
                if nr
                else re.split(r", | & ", cells[-4] if "(a)." in text else cells[0])
            )
            for residence in ["NRE", "NRO"] if nr else ["Domestic"]:
                for variant in variants:
                    product = "current" if "Current" in variant else "savings"
                    variant = re.sub(
                        r" (?:Savings Account|Savings|Account)$", "", variant
                    )
                    for branch, cell in zip(header, cells[-2:], strict=True):
                        add(
                            "account",
                            product,
                            variant,
                            "minimum balance",
                            cell,
                            residency=residence,
                            location_category=branch,
                        )
                if "(a)." in text:
                    for clause in re.split(r"\([a-g]\)\.? ", cells[-3])[1:]:
                        amounts = re.findall(r"\d+ (?:[Ll]akhs?|[Cc]rores?)", clause)
                        extra = {}
                        if "less than" in clause:
                            extra["amount_below"] = amounts[-1]
                        if "from" in clause or "above" in clause:
                            extra["amount_min"] = amounts[0]
                        add(
                            "account",
                            "savings",
                            variant,
                            "rate",
                            clause.strip(),
                            residency=residence,
                            **extra,
                        )
                if "NA" in cells:
                    add("account", product, variant, "rate", "NA", residency=residence)
        elif path[0] == "Locker annual rent" and len(cells) == 5:
            for label, cell in zip(header, cells[1:], strict=True):
                add(
                    "locker",
                    "locker",
                    "",
                    "rent",
                    cell,
                    ["rates-4-1-5"],
                    size=cells[0],
                    location_category=label,
                )
        elif path[0] == "Housing Loan/LAP":
            extra = {"rate_type": path[1].split()[0]}
            if "Category" not in cells[0]:
                extra["tenure"] = cells[0]
            for product in ["home", "lap"]:
                for attr, cell in zip(
                    ["rate", "processing fee"], cells[1:], strict=True
                ):
                    add("loan", product, "", attr, cell, **extra)
        elif path[0] == "Loans" and "Loan amount Rs." in text:
            for label, cell in re.findall(
                r"(HL|LAP)[ -]+(Loan amount Rs\. [\d ]+lakhs to \d+ lakhs)", text
            ):
                add("loan", "home" if label == "HL" else "lap", "", "limit", cell)
        elif path[0] == "Loans" and len(cells) == 4:
            product = (
                cells[1]
                .removesuffix(" New")
                .removesuffix(" Used")
                .removesuffix(" Loans")
                .removesuffix(" Loan")
            )
            extra = (
                {"vehicle": cells[1].split()[-1]}
                if cells[1].endswith((" New", " Used"))
                else {}
            )
            for attr, cell in zip(["rate", "processing fee"], cells[2:], strict=True):
                add("loan", product, "", attr, cell, **extra)
        elif path[0] == "Credit cards" and len(cells) == 2:
            credit(cells[0], cells[1], path[-1], add)
        elif path[0] == "Debit cards" and len(cells) == 2:
            debit(cells[0], cells[1], add)
        elif path[0] == "Drafts":
            if "INR 200" in text:
                paid, free = text.split(" - INR 200 - ")
                for names, cell in [
                    (paid, "INR 200"),
                    (free.split("Free for ")[1], "Free"),
                ]:
                    for name in names.split("/"):
                        for attr in ("annual fee", "replacement fee"):
                            add("debit", "debit card", name.strip(), attr, cell)
            elif len(cells) == 2:
                add(
                    "payment",
                    "draft",
                    "NRI" if "NRI" in path[-1] else "Domestic",
                    cells[0].lower(),
                    cells[1],
                )
        elif path[0].startswith("Collection") or path[0] == "Cheque return charges":
            payments(cells, add)
    return rows


def credit(label, cell, section, add):
    def fee(variant, attr, display):
        add("credit", "credit card", variant.strip(), attr, display)

    if section == "Annual fees":
        name = re.sub(r" (?:Credit )?Card$", "", label, flags=re.IGNORECASE)
        attr = (
            "monthly fee"
            if "monthly" in cell.lower()
            else "joining fee"
            if "joining" in cell
            else "annual fee"
        )
        fee(name, attr, cell)
    elif label.startswith("Cash Advance"):
        standard, exceptions = cell.split(". Zero")
        fee("other", "cash advance", standard)
        for name in exceptions.split(" for ")[1].split(" and "):
            fee(name, "cash advance", "Zero cash withdrawal fee")
    elif label.startswith("Interest Charges"):
        for variant, value in re.findall(
            r"(Zenith\+ Card|AU CA|All other AU Retail Cards): ([^)]*\))", cell
        ):
            fee(variant.removesuffix(" Card"), "revolving interest", value)
    elif label.startswith("Foreign Currency"):
        # Each group ends at the rate, not at a comma within a variant list.
        for names, value in re.findall(r"([^:]+): (\d+\.\d+%|NIL)", cell):
            for name in re.split(r",| and | & ", names):
                if name.strip():
                    fee(name, "markup", value)
    elif label.startswith("EMI Conversion"):
        for name, display in re.findall(
            r"(Xpress EMI|Instant EMI): (.+?)(?= Instant EMI:|$)", cell
        ):
            fee(name, "emi conversion", display)
    elif "SmartLoan" in label:
        for item in cell.split(". "):
            key, value = item.split(": ")
            fee(label, key.lower(), value)
    else:
        fee("", label.lower().removesuffix(" charges"), cell)


def debit(label, cell, add):
    def fee(variant, attr, display, **raw):
        add("debit", "debit card", variant, attr, display, **raw)

    if label == "Other Charges":
        for variant, display in [
            ("other", "₹ 300"),
            ("ivy", "₹ 0"),
            ("Shakti", "₹ 280"),
        ]:
            fee(variant, "replacement fee", display)
        for variant, display in re.findall(
            r"(ivy|Eternity|Royale|Other card variants) - ([\d.]+%)", cell
        ):
            fee(variant, "markup", display)
        for name in ("Royale Chartered Accountant", "Royale Company Secretary"):
            fee(name, "markup", re.search(r"([\d.]+%) for Royale", cell)[1])
        fee("", "gst", cell.split("GST applicable at ")[1])
        return
    name = label.removeprefix("AU ").removesuffix(" Debit Card")
    base, _, exceptions = cell.partition(" (")
    fee(name, "annual fee", base)
    if "No Fee for " in exceptions:
        if exceptions.startswith("₹"):
            value, variant = exceptions.split(", ")[0].split(" for ")
            fee(variant, "annual fee", value)
        names = exceptions.split("No Fee for ")[1].split(". ")[0].rstrip(")")
        for variant in re.split(r", | & ", names):
            fee(variant, "annual fee", "No Fee")
    if "2nd year" in exceptions:
        fee("Value Salary Account", "annual fee", "free", occurrence="1st year")
        fee("Value Salary Account", "annual fee", "₹349", occurrence="2nd year onwards")


def payments(cells, add):
    if len(cells) == 2 and "delivery" in cells[1]:
        add("payment", "cheque collection", cells[0], "delivery fee", cells[1])
    elif len(cells) > 1 and "Money Transfer" in cells[1]:
        channel = cells[1].split()[0]
        add(
            "payment", "transfer", "", "fee", "Nil", channel=channel, direction="Inward"
        )
        outward = cells[-1].removeprefix("Outward = ")
        if channel == "RTGS":
            add(
                "payment",
                "transfer",
                "",
                "fee",
                outward,
                channel=channel,
                direction="Outward",
            )
        else:
            for band, value in re.findall(
                r"(Up to [\d,]+(?: Lakh)?|Above 1 Lakh|>[\d,]+(?: to [\d,]+)?)\s*: (₹ [\d.]+(?:/ transaction)?)",
                outward,
            ):
                numbers = re.findall(r"[\d,]+(?: Lakh)?", band)
                raw = (
                    {"amount_max": numbers[-1]}
                    if band.startswith("Up") or len(numbers) > 1
                    else {}
                )
                if not band.startswith("Up"):
                    raw["amount_above"] = numbers[0]
                # IMPS has one unlabeled charge column next to Inward = Nil.
                if "Outward" in cells[-1]:
                    raw["direction"] = "Outward"
                add("payment", "transfer", "", "fee", value, channel=channel, **raw)
    elif cells[0].startswith("For ") and len(cells) == 3:
        variant = cells[0].removeprefix("For ")
        add("payment", "cheque return", variant, "fee", cells[1], direction="Outward")
        for item in cells[2].split("; "):
            parts = item.split(" - ")
            raw = {"occurrence": parts[0]} if len(parts) > 1 else {}
            add(
                "payment",
                "cheque return",
                variant,
                "fee",
                parts[-1],
                direction="Inward",
                **raw,
            )
    elif len(cells) == 3 and cells[1] in {"Cheque Book Issue", "No Dues Certificate"}:
        add("payment", cells[1], "", "fee", cells[2])


def docx(p, add):
    text = p["text"]
    path = p["section"]
    pid = p["id"]
    if pid in {"assets-p48", "assets-p50", "assets-p52", "assets-p54"}:
        add("loan", "personal", "", path[-1].lower(), text)
    if pid in {"assets-p56", "assets-p57", "assets-p58"}:
        add("loan", "personal", "", "foreclosure", text, period=text.split(":")[0])
    if pid == "assets-p7":
        add("loan", "personal", "", "limit", text)
    if pid == "assets-t4-2":
        add("loan", "micro business", "", "minimum loan", text.split(" = ")[-1])
    if pid == "assets-t10-1":
        add("loan", "gold", "", "minimum loan", text.split(" = ")[-1])
    if pid == "mf-p14":
        add("investment", "mutual funds", "", "minimum investment", text)
    if pid == "casa-p955":
        add("deposit", "rd", "", "uplift", text, customer_category="Senior")
    if pid == "casa-p948":
        add("deposit", "fd", "", "tenure", text)
    variant = path[0].removeprefix("AU ").removesuffix(" Savings Account")
    # A debit card limit is not an account's general cash transaction limit.
    if path[-1] == "Debit Card Benefits" and (
        daily := re.fullmatch(r"Daily (.+?) limit of (Rs [0-9,]+)\.", text)
    ):
        add(
            "account",
            "savings",
            variant,
            daily[1] + " limit",
            daily[2],
            channel="Debit Card",
            period="Daily",
        )
    if path[-1] == "Credit Limits" and re.search(r"Rs [0-9,]+", text):
        add("account", "savings", variant, "monthly credit limit", text)
    if path[-1] == "Cash Transaction Limits" and ":" in text:
        attr, value = text.split(": ", 1)
        add(
            "account",
            "savings",
            variant,
            attr.lower().removesuffix(" limit") + " limit",
            value,
            channel="Cash Transaction",
        )
    if " | " not in text or " = " not in text:
        return
    cells = [cell.split(" = ", 1) for cell in split(text)]
    if any(len(c) != 2 for c in cells):
        return
    key, label = cells[0]
    value = cells[1][1]
    if path[-1] == "Fees & Charges" or label == "Processing Fee":
        if "Gold Loan" in path[0]:
            add(
                "loan",
                "gold",
                "",
                label.split(" (")[0].lower(),
                value,
                **({"period": "within 90 days"} if "90 days" in label else {}),
            )
        else:
            attr = "minimum balance" if "Balance" in label else label.lower()
            add("account", "savings", variant, attr, value)
    elif key == "Transaction" and cells[1][0] == "Limit":
        add(
            "account",
            "savings",
            variant,
            label.lower() + " limit",
            value,
            channel="Cash Transaction",
        )
    elif key == "Product" and cells[1][0] == "Minimum Amount":
        name = {
            "Fixed Deposit": "fd",
            "Recurring Deposit": "rd",
            "FCNR Deposit": "fcnr",
        }.get(label, label)
        add("deposit", name, "", "minimum deposit", value)
    elif key == "Account Type" and cells[1][0] == "Balance Requirement":
        add("account", "current", label, "minimum balance", value)
    elif key == "Branch Type":
        for field, display in cells[1:]:
            add(
                "account",
                "savings",
                variant,
                field.lower(),
                display,
                location_category=label.split()[0],
            )
    elif key == "Feature" and re.search(
        "Debit Card Fee|Remittance Charges|Minimum Balance Penalty|Locker Benefit",
        label,
    ):
        for variant, display in cells[1:]:
            add("account", "savings", variant, label.lower(), display)
    elif path[-1] == "Balance Requirement":
        add("account", "savings", variant, label.lower(), value)


def build():
    raw = (BASE / "passages.jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unapproved KB")
    passages = {p["id"]: p for p in map(json.loads, raw.splitlines())}
    rows = compile_rows(passages)
    by_id = defaultdict(list)
    for row in rows:
        for key in row["source_passages"]:
            by_id[key].append(row["id"])
    sheet = [p for p in passages.values() if p["id"].startswith("rates-")]
    exceptions = {
        "rates-1-0-2": "Effective date metadata",
        "rates-1-1-4": "Savings account heading",
        "rates-1-2-0": "Non-resident heading",
        "rates-2-0-0": "Term deposits heading",
        "rates-3-1-14": "Personal loan heading",
        "rates-4-0-12": "Commercial banking heading",
        "rates-4-0-16": "Micro business heading",
        "rates-5-0-0": "Credit cards heading",
        "rates-6-0-2": "Debit cards heading",
        "rates-6-0-13": "Drafts heading",
        "rates-7-0-0": "Collection heading",
        "rates-7-0-8": "Cheque column headings",
    }
    numeric = [p["id"] for p in sheet if re.search(r"\d", p["text"])]
    missing = [pid for pid in numeric if not by_id[pid] and pid not in exceptions]
    if missing:
        raise ValueError(("Unmapped", missing))
    clashes = conflicts(rows)
    return (
        {
            "kb_sha256": DIGEST,
            "rows": rows,
            "conflicts": [[r["id"] for r in g] for g in clashes],
        },
        sheet,
        by_id,
        exceptions,
    )


def main():
    data, sheet, index, excluded = build()
    rows = data["rows"]
    raw = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    (BASE / "rate_table.json").write_text(raw)
    with (BASE / "rate_table.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    k: json.dumps(v, ensure_ascii=False, sort_keys=True)
                    if isinstance(v, (dict, list))
                    else v
                    for k, v in row.items()
                }
            )
    summary = Counter(r["family"] for r in rows)
    lines = [
        "# D-074 · SIMULATED rate and fee coverage",
        "",
        f"Approved KB `{DIGEST}`. Generated by `uv run --frozen python scripts/compile_rate_table.py`. Review [CSV](../../data/kb/rate_table.csv).",
        "",
        f"{len(rows)} rows across {len(summary)} families. {len(sheet)} sheet passages. {sum(bool(re.search('[0-9]', p['text'])) for p in sheet)} contain digits. Zero unmapped numeric value passages.",
        "",
        ", ".join(f"{k} {v}" for k, v in sorted(summary.items())) + ".",
        "",
        "The compiler checks literal display spans and condition evidence. Numeric bounds derive from the adjacent source labels. Whole years use 365 days and residual months use 30 days. Upper bounds are inclusive, using whole currency units. The standard FD column is callable. The unlabeled IMPS bands sit beside the explicit inward waiver. DOCX dates remain null when unstated. Compound cells retain the full wording. Only simple values support arithmetic.",
        "",
        f"## KB conflicts ({len(data['conflicts'])})",
        "",
    ]
    by_id = {r["id"]: r for r in rows}
    for group in data["conflicts"]:
        lines.append(
            "- " + " vs ".join(f"{x} ({by_id[x]['display_text']})" for x in group)
        )
    lines += ["", "## Rate sheet", "", "| Passage | Rows or reason |", "|---|---|"]
    for p in sheet:
        pid = p["id"]
        evidence = ", ".join(index[pid]) or excluded.get(
            pid, "Heading or note without a figure"
        )
        lines.append(f"| {pid} | {evidence} |")
    REPORT.parent.mkdir(exist_ok=True, parents=True)
    REPORT.write_text("\n".join(lines) + "\n")
    print(
        len(rows),
        summary,
        len(data["conflicts"]),
        hashlib.sha256(raw.encode()).hexdigest(),
    )


if __name__ == "__main__":
    main()
