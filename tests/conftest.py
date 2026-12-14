import os
from uuid import uuid4

import psycopg
import pytest
from psycopg.conninfo import make_conninfo
from pydantic import SecretStr

from app.contracts import Confirmation, Keypad, Proposal
from bank.seed import seed
from control.policy import Control

TEST_KEY = b"test-only-hmac-key".ljust(32, b"_")


@pytest.fixture(scope="session")
def simulation():
    url = os.getenv("DATABASE_URL")
    if not url:
        pytest.skip("requires PostgreSQL")
    schema = "test_" + uuid4().hex
    dsn = make_conninfo(url, options=f"-csearch_path={schema}")
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
        try:
            with psycopg.connect(dsn) as conn:
                demo = seed(conn)
                for entry in demo:
                    entry["code"] = SecretStr(entry["code"])
                conn.execute("CREATE TABLE initial AS SELECT * FROM card_controls")
            yield dsn, demo
        finally:
            admin.execute(f"DROP SCHEMA {schema} CASCADE")


@pytest.fixture
def db(simulation):
    dsn, _ = simulation
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("DELETE FROM verified_call")
        conn.execute("UPDATE keypad_credential SET locked_until=NULL,failures=0")
        conn.execute("DELETE FROM card_write")
        conn.execute("DELETE FROM card_controls")
        conn.execute(
            "DELETE FROM debit_card WHERE card_id NOT IN (SELECT card_id FROM initial)"
        )
        conn.execute("INSERT INTO card_controls SELECT * FROM initial")
        yield conn


class Caller:
    def __init__(self, db, demo):
        self.control = Control(db, TEST_KEY)
        self.entry = Keypad(call_id=uuid4(), **demo)
        self.ids = self.entry.model_dump(exclude={"code"})
        self.signature = None

    def verify(self):
        response = self.control.keypad(self.entry)
        assert response.code == "VERIFIED"
        self.signature = response.fields["signature"]

    def propose(self, intent, action=None, **entities):
        response = self.control.propose(
            Proposal(**self.ids, intent=intent, action=action, entities=entities),
            self.signature,
        )
        assert response.bank == "SIMULATED"
        return response

    def prepare(self, action="temporary_block", **entities):
        response = self.propose("debit_action", action, **entities)
        assert response.code == "CONFIRM_REQUIRED"
        return Confirmation(
            **self.ids,
            request_id=response.fields["request_id"],
            last4=response.fields["last4"],
            action=action,
        )

    def confirm(self, event):
        response = self.control.confirm(event, self.signature)
        assert response.bank == "SIMULATED"
        return response


@pytest.fixture
def caller(db, simulation):
    return Caller(db, simulation[1][0])


@pytest.fixture
def verified(caller):
    caller.verify()
    return caller
