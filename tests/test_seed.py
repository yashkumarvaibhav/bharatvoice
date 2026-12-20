import os
from datetime import date
from uuid import uuid4

import openpyxl
import psycopg
import pytest

from bank.seed import BOOK, seed, validate


@pytest.fixture(scope="module")
def book():
    return openpyxl.load_workbook(BOOK, data_only=True)


def test_import(book):
    products, customers, accounts, cards, txns = validate(book)
    assert list(map(len, (products, customers, accounts, cards, txns))) == [
        6,
        100,
        177,
        79,
        1742,
    ]
    assert all(isinstance(row[2], date) for row in txns)
    assert all(
        row[i] is None or type(row[i]) is date
        for row in customers
        for i in (5, 10, 15, 16)
    )
    assert all(type(x) is bool for row in cards for x in row[2:])


@pytest.mark.parametrize(
    "sheet,cell,value",
    [
        (0, "A3", "Unknown"),
        (1, "F2", -1),
        (1, "F2", "10"),
        (1, "E2", "unknown"),
        (1, "V2", "yes"),
        (1, "N2", "101.00%"),
        (3, "B2", "31-Feb-2026"),
        (3, "A2", "missing"),
        (3, "A1744", "extra"),
    ],
)
def test_invalid(book, sheet, cell, value):
    target = book.worksheets[sheet][cell]
    old = target.value
    try:
        target.value = value
        with pytest.raises(ValueError):
            validate(book)
    finally:
        target.value = old
        if cell == "A1744":
            book.worksheets[sheet].delete_rows(1744)


@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="requires PostgreSQL")
def test_reseed():
    with (
        psycopg.connect(os.environ["DATABASE_URL"]) as conn,
        conn.transaction(force_rollback=True),
    ):
        schema = "seed_" + uuid4().hex
        conn.execute(f"CREATE SCHEMA {schema}")
        conn.execute(f"SET LOCAL search_path TO {schema}")
        assert len(seed(conn)) == 100
        conn.execute("UPDATE card_controls SET block_state='TEMPORARY', ecom=false")
        assert seed(conn) == []
        assert conn.execute(
            "SELECT count(distinct salt),count(distinct digest) FROM keypad_credential"
        ).fetchone() == (100, 100)
        for statement in [
            "UPDATE audit_event SET detail=NULL",
            "DELETE FROM audit_event",
            "TRUNCATE audit_event CASCADE",
        ]:
            with pytest.raises(psycopg.errors.RaiseException), conn.transaction():
                conn.execute(statement)
        for table, n in [
            ("customer", 100),
            ("savings", 177),
            ("bank_transaction", 1742),
            ("debit_card", 79),
            ("card_controls", 79),
        ]:
            assert conn.execute(f"SELECT count(*) FROM {table}").fetchone() == (n,)
        assert conn.execute(
            "SELECT count(*) FROM card_controls WHERE block_state='TEMPORARY' AND NOT ecom"
        ).fetchone() == (79,)
        assert conn.execute(
            "SELECT bool_and(length(last4)=4) FROM savings_labels"
        ).fetchone() == (True,)


def test_rotation_and_private_file(simulation, db, tmp_path):
    import json

    from control.verifier import save_demo

    path = tmp_path / ".demo-codes.json"
    with db.transaction(force_rollback=True):
        before = dict(db.execute("SELECT customer_id,digest FROM keypad_credential"))
        rotated = seed(db, rotate=True)
        save_demo(rotated, path)
        assert path.stat().st_mode & 0o777 == 0o600
        assert len(json.loads(path.read_text())) == 100
        changed = {
            str(customer)
            for customer, digest in db.execute(
                "SELECT customer_id,digest FROM keypad_credential"
            )
            if digest != before[customer]
        }
        assert changed == {item["customer_id"] for item in simulation[1]}
