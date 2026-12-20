"""Compare the authenticated SIMULATED viewer directly with workbook cells."""

import json
import os
from collections import Counter, defaultdict
from datetime import datetime

import openpyxl
import pytest

from bank.seed import BOOK
from tests.test_caller import phone, records  # noqa: F401


def day(value):
    if isinstance(value, str):
        value = datetime.strptime(value, "%d-%b-%Y")
    return value.date().isoformat()


def test_all_records(records, db, simulation):  # noqa: F811
    book = openpyxl.load_workbook(BOOK, read_only=True, data_only=True)
    rows = list(book["Customer_Master"].values)[1:]
    transactions = defaultdict(list)
    for account, date, text, direction, amount in list(
        book["Last_5_Transactions"].values
    )[1:]:
        transactions[account].append((day(date), text, direction, str(amount)))
    book.close()
    secrets = {str(r[i]) for r in rows for i in (1, 2, 3, 6, 9) if r[i]}
    secrets.update(e["code"].get_secret_value() for e in simulation[1])
    secrets.update(e["customer_id"] for e in simulation[1])
    directory = records.get("/customers")
    assert directory.headers["cache-control"] == "no-store"
    listing = directory.json()["customers"]
    assert len(rows) == len(listing) == 100
    if any(value in directory.text for value in secrets):
        pytest.fail("Unmasked identifier or credential in directory")

    counts = Counter()
    for n, (row, summary) in enumerate(zip(rows, listing, strict=True), 1):
        profile = {
            "name": row[0],
            "mobile_last4": str(row[1])[-4:],
            "cif_last4": row[2][-4:],
            "number": n,
        }
        assert summary == profile
        response = records.get(f"/records/{n}")
        if any(value in response.text for value in secrets):
            pytest.fail(f"Unmasked identifier or credential in record {n}")
        data = response.json()
        assert data["bank"] == "SIMULATED" and data["total"] == 100
        assert {k: data[k] for k in profile} == profile
        assert not data["changes"] and not data["legacy"]
        accounts, expected = [], []
        for slot in (1, 2, 3):
            account, kind, balance = row[3 * slot : 3 * slot + 3]
            if not account:
                continue
            label = {"slot": slot, "last4": account[-4:]}
            accounts.append(label | {"type": kind, "balance": str(balance)})
            for date, text, direction, amount in transactions[account]:
                expected.append(
                    label
                    | {
                        "date": date,
                        "description": text,
                        "direction": direction,
                        "amount": amount,
                    }
                )
        assert data["accounts"] == len(accounts)
        assert data["savings"] == accounts
        counts["accounts"] += len(accounts)
        actual = data["transactions"]
        assert [r["date"] for r in actual] == sorted(
            (r["date"] for r in actual), reverse=True
        )
        # Preserve multiplicity even when all displayed columns coincide.
        assert Counter(json.dumps(r, sort_keys=True) for r in actual) == Counter(
            json.dumps(r, sort_keys=True) for r in expected
        )
        counts.update(r["direction"] for r in actual)
        counts["transactions"] += len(actual)

        if row[12] is not None:
            counts["fd"] += 1
            assert data["fd"] == {
                "balance": str(row[12]),
                "rate_pct": row[13].rstrip("%"),
                "maturity": day(row[14]),
            }
        else:
            assert data["fd"] is None
        if row[15] is not None:
            counts["loan"] += 1
            assert data["loan"] == {
                "balance": str(row[15]),
                "emi_amount": str(row[16]),
                "paid": row[17],
                "remaining": row[18],
                "due": day(row[19]),
            }
        else:
            assert data["loan"] is None
        if row[20]:
            counts["debit_card"] += 1
            assert data["cards"] == [
                {
                    "last4": row[20],
                    "block_state": "UNBLOCKED",
                    "ecom": row[21] == "Enabled",
                    "pos": row[22] == "Enabled",
                    "atm": row[23] == "Enabled",
                }
            ]
        else:
            assert not data["cards"]
        if row[24]:
            counts["credit_card"] += 1
            counts["type_missing"] += int(row[25] is None)
            counts["due_before_bill"] += int(day(row[28]) < day(row[29]))
            assert data["credit"] == {
                "last4": row[24],
                "type": row[25],
                "outstanding": str(row[26]),
                "limit": str(row[27]),
                "due": day(row[28]),
                "bill": day(row[29]),
            }
        else:
            assert data["credit"] is None
    assert counts == {
        "accounts": 177,
        "transactions": 1742,
        "Debit": 986,
        "Credit": 756,
        "fd": 67,
        "loan": 52,
        "debit_card": 79,
        "credit_card": 82,
        "type_missing": 25,
        "due_before_bill": 26,
    }


def test_repeated_posting_stays_with_its_owner(records, db):  # noqa: F811
    before = records.get("/records/1").json()["transactions"]
    other = records.get("/records/2").json()["transactions"]
    row = db.execute("""INSERT INTO bank_transaction
       SELECT -1,t.account_no,t.txn_date,t.description,t.txn_type,t.amount
       FROM bank_transaction t JOIN savings s USING(account_no)
       WHERE s.cif=(SELECT cif FROM customer ORDER BY cif LIMIT 1)
       ORDER BY t.txn_date DESC,t.source_row LIMIT 1 RETURNING source_row""").fetchone()
    try:
        after = records.get("/records/1").json()["transactions"]
        assert after == [before[0], *before]
        assert records.get("/records/2").json()["transactions"] == other
    finally:
        db.execute("DELETE FROM bank_transaction WHERE source_row=%s", row)


def test_records_reject_mutation_and_wrong_role(records, monkeypatch):  # noqa: F811
    for path in ("/customers", "/records/1"):
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            assert records.request(method, path).status_code == 405
    records.cookies.clear()
    for path in ("/customers", "/records/1"):
        assert (
            records.get(path, auth=("admin", "ordinary-invitation")).status_code == 401
        )

    monkeypatch.setenv("DEMO_ACCESS_CODE", os.environ["BV_ADMIN_KEY"])
    assert records.get("/customers").status_code == 503
