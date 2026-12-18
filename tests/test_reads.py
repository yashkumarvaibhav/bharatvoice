from datetime import date
from uuid import uuid4

from app.contracts import Keypad, Proposal


def test_j2_and_relationship(verified, db):
    v = verified
    accounts = db.execute(
        """SELECT last4,balance FROM savings_labels JOIN keypad_credential USING(cif)
         WHERE customer_id=%s ORDER BY slot""",
        (v.entry.customer_id,),
    ).fetchall()
    choices = v.propose("balance")
    assert choices.code == "CHOOSE_ACCOUNT"
    assert choices.fields == {"labels": [a[0] for a in accounts]}
    first = choices.fields["labels"][0]
    assert (
        v.propose("balance", last4=first).fields
        == v.propose("balance", slot=1).fields
        == {"last4": first, "balance": accounts[0][1]}
    )
    assert v.propose("balance", slot=2, last4=first).code == "NOT_FOUND"
    assert v.propose("balances").fields == {
        "accounts": [{"last4": label, "balance": b} for label, b in accounts]
    }
    assert "ledger_balance" in v.propose("available_difference", slot=1).gaps
    fd, loan, emi, due, paid, left, outstanding, limit = db.execute(
        """SELECT fd_balance,loan_balance,emi_amount,emi_due,
        emis_paid,emis_left,cc_outstanding,cc_limit FROM customer JOIN keypad_credential USING(cif)
        WHERE customer_id=%s""",
        (v.entry.customer_id,),
    ).fetchone()
    assert v.propose("deposits_loans").fields == {
        "recorded_deposits": fd + sum(b for _, b in accounts),
        "loan_balance": loan,
    }
    assert v.propose("fd_summary").fields["fd_balance"] == fd
    assert v.propose("emi_due").fields == {"emi_due": due, "emi_amount": emi}
    assert v.propose("emi_counts").fields == {"emis_paid": paid, "emis_left": left}
    assert v.propose("loan_outstanding").fields == {"loan_balance": loan}
    assert v.propose("cc_available").fields == {
        "last4": v.propose("products").fields["credit"],
        "cc_outstanding": outstanding,
        "cc_limit": limit,
    }
    assert set(v.propose("pos_status").fields) == {"last4", "pos"}
    assert "account_link" in v.propose("debit_products").gaps


def test_contradictory_dates(caller, simulation):
    entry = Keypad(call_id=uuid4(), **simulation[1][2])
    auth = caller.control.keypad(entry)
    for intent in ["due_first", "cc_payment", "cc_summary", "statement", "cc_dates"]:
        p = Proposal(
            call_id=entry.call_id, customer_id=entry.customer_id, intent=intent
        )
        response = caller.control.propose(p, auth.fields["signature"])
        assert "inconsistent_credit_dates" in response.gaps
        assert not {"cc_due", "cc_bill"} & response.fields.keys()


def test_multiple_cards(verified, db):
    v = verified
    own = v.propose("debit_status").fields["last4"]
    extra = "0000" if own != "0000" else "0001"
    db.execute(
        """WITH added AS (INSERT INTO debit_card(cif,last4)
        SELECT cif,%s FROM keypad_credential WHERE customer_id=%s RETURNING card_id)
        INSERT INTO card_controls(card_id,ecom,pos,atm) SELECT card_id,false,false,false FROM added""",
        (extra, v.entry.customer_id),
    )
    for intent, action in [("switches", None), ("debit_action", "permanent_block")]:
        response = v.propose(intent, action)
        assert response.code == "CHOOSE_CARD" and response.fields == {
            "labels": sorted([own, extra])
        }
    assert v.confirm(v.prepare(last4=extra)).code == "APPLIED"
    assert v.propose("debit_status", last4=own).fields["block_state"] == "UNBLOCKED"


def test_transaction_filters(verified):
    v = verified
    period = {"start": date(2026, 7, 1), "end": date(2026, 7, 15)}
    rows = v.propose("transactions", direction="Debit", above=737, **period)
    assert rows.gaps == ("partial_history",)
    assert [
        (r["txn_date"], r["amount"], r["txn_type"]) for r in rows.fields["transactions"]
    ] == [(date(2026, 7, 13), 2219, "Debit")]
    assert v.propose("upi_total", **period).fields == {"recorded_upi_debits": 2219}
    assert v.propose("transactions", above=90029, **period).code == "DATA_GAP"
    assert (
        v.propose("last_debit", end=period["end"]).fields["transactions"][0]["amount"]
        == 737
    )
    assert v.propose("upi_total").code == "DENIED_INPUT"
