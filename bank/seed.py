"""Validate the fixed SIMULATED workbook before writing anything to PostgreSQL."""

import argparse
import os
import re
from datetime import datetime
from pathlib import Path

import openpyxl
import psycopg

from control.verifier import DEMO_FILE, provision, save_demo

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "data/organiser/Inbound_Voice_Agent_Dummy_Data.xlsx"


def check(ok, field):
    if not ok:
        raise ValueError(f"Invalid workbook: {field}")


def parsed(value):
    if isinstance(value, datetime):
        return value.date()
    try:
        return datetime.strptime(value, "%d-%b-%Y").date()
    except (ValueError, TypeError):
        raise ValueError("Invalid workbook date") from None


def complete(values):
    check(
        all(x is None for x in values) or all(x is not None for x in values),
        "partial product",
    )
    return values[0] is not None


def money(*values):
    check(
        all(type(x) is int and x >= 0 for x in values),
        "nonnegative whole rupees or counts",
    )


def validate(book):
    dictionary, master, mapping, transactions = [
        book[k]
        for k in (
            "Data Dictionary",
            "Customer_Master",
            "Acct Debit card Mapping",
            "Last_5_Transactions",
        )
    ]
    columns = [r[0] for r in dictionary.values]
    for sheet, start, n, size in [
        (master, 2, 30, 100),
        (mapping, 35, 2, 6),
        (transactions, 40, 5, 1742),
    ]:
        check(sheet.max_row == size + 1, sheet.title + " count")
        check(
            [str(k).lower() for k in next(sheet.values)]
            == [str(k).lower() for k in columns[start : start + n]],
            sheet.title + " dictionary",
        )
    products = dict(list(mapping.values)[1:])
    check(
        len(products) == 6
        and all(
            isinstance(v, str) and v.strip() for pair in products.items() for v in pair
        ),
        "product mapping",
    )
    customers = []
    accounts = []
    cards = []
    txns = []
    seen = set()
    cifs = set()
    for r in list(master.values)[1:]:
        name, mobile, cif = r[:3]
        check(
            isinstance(name, str)
            and name.strip()
            and type(mobile) is int
            and len(str(mobile)) == 10
            and mobile > 0,
            "identity",
        )
        check(
            isinstance(cif, str)
            and re.fullmatch(r"CIF[0-9]{6}", cif)
            and cif not in cifs,
            "CIF",
        )
        cifs.add(cif)
        check(r[3] is not None, "primary account")
        for slot in range(1, 4):
            number, kind, balance = r[slot * 3 : slot * 3 + 3]
            if complete((number, kind, balance)):
                check(
                    isinstance(number, str)
                    and re.fullmatch("[0-9]{11}", number)
                    and number not in seen,
                    "account",
                )
                check(kind in products, "unmapped account type")
                money(balance)
                seen.add(number)
                accounts.append((number, cif, slot, kind, balance))
        fd, rate, maturity, loan, emi, paid, left, due, debit, *rest = r[12:]
        flags = rest[:3]
        cc, kind, outstanding, limit, payment, bill = rest[3:]
        if complete((fd, rate, maturity)):
            money(fd)
            check(
                isinstance(rate, str)
                and re.fullmatch(r"[0-9]+\.[0-9]{2}%", rate)
                and 0 < float(rate[:-1]) <= 100,
                "FD rate",
            )
            rate = rate[:-1]
            maturity = parsed(maturity)
        if complete((loan, emi, paid, left, due)):
            money(loan, emi, paid, left)
            due = parsed(due)
        for label in (cc, debit):
            check(
                label is None
                or (isinstance(label, str) and re.fullmatch("[0-9]{4}", label)),
                "card label",
            )
        if complete((debit, *flags)):
            check(all(f in ("Enabled", "Disabled") for f in flags), "controls")
            cards.append((cif, debit, *(f == "Enabled" for f in flags)))
        check(
            kind is None or (cc and isinstance(kind, str) and kind.strip()),
            "credit product",
        )
        if complete((cc, outstanding, limit, payment, bill)):
            money(outstanding, limit)
            check(outstanding <= limit and limit > 0, "credit limit")
            payment = parsed(payment)
            bill = parsed(bill)
        customers.append(
            (
                cif,
                name,
                str(mobile),
                fd,
                rate,
                maturity,
                loan,
                emi,
                paid,
                left,
                due,
                cc,
                kind,
                outstanding,
                limit,
                payment,
                bill,
            )
        )
    check(len(cards) == 79 and len(accounts) == 177, "card or account count")
    for i, (number, date, desc, direction, amount) in enumerate(
        list(transactions.values)[1:], 2
    ):
        check(
            number in seen
            and isinstance(desc, str)
            and desc.strip()
            and direction in ("Credit", "Debit"),
            "transaction",
        )
        money(amount)
        check(amount > 0, "transaction amount")
        txns.append((i, number, parsed(date), desc, direction, amount))
    return products, customers, accounts, cards, txns


def seed(conn, path=BOOK, *, rotate=False, previous=DEMO_FILE):
    products, customers, accounts, cards, txns = validate(
        openpyxl.load_workbook(path, data_only=True)
    )
    with conn.transaction(), conn.cursor() as cur:
        cur.execute((ROOT / "db/schema.sql").read_text())
        for table, rows in [
            ("card_product", list(products.items())),
            ("customer", customers),
            ("savings", accounts),
            ("bank_transaction", txns),
        ]:
            params = ",".join(["%s"] * len(rows[0]))
            cur.executemany(
                f"INSERT INTO {table} VALUES ({params}) ON CONFLICT DO NOTHING", rows
            )
        for cif, label, *flags in cards:
            cur.execute(
                "INSERT INTO debit_card(cif,last4) VALUES (%s,%s) ON CONFLICT(cif,last4) DO NOTHING",
                (cif, label),
            )
            cur.execute(
                "INSERT INTO card_controls(card_id,ecom,pos,atm) SELECT card_id, %s,%s,%s FROM debit_card WHERE cif=%s AND last4=%s ON CONFLICT DO NOTHING",
                (*flags, cif, label),
            )
        cur.execute(
            "SELECT count(DISTINCT cif) FROM debit_product_candidates JOIN card_controls USING(card_id) JOIN debit_card USING(card_id)"
        )
        check(cur.fetchone()[0] == len(cards), "mapped controls")
        return provision(cur, [r[0] for r in customers], rotate, previous=previous)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rotate-demo", action="store_true")
    args = parser.parse_args()
    try:
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            demo = seed(conn, rotate=args.rotate_demo)
            # Stage before commit so a file error cannot strand new credentials.
            staging = DEMO_FILE.with_suffix(".pending")
            save_demo(demo, staging)
        if demo:
            staging.replace(DEMO_FILE)
    except (psycopg.Error, OSError, ValueError):
        raise SystemExit(
            "SIMULATED bank seed failed. Check database, workbook and private operator file."
        ) from None
    print("SIMULATED bank seeded")
