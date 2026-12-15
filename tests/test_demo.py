"""SIMULATED live demo, with two open connections to the same seed."""

from contextlib import ExitStack

import pytest

from app.live import open_call
from control import verifier
from control.local import Stale


def test_isolated_calls(monkeypatch, simulation, db):
    dsn, entries = simulation
    monkeypatch.setenv("DATABASE_URL", dsn)
    monkeypatch.setenv("DIALOGUE", "rules")
    key = b"x" * 32
    with ExitStack() as stack:

        def start():
            call = open_call(key)
            stack.callback(call.control.conn.close)
            stack.callback(call.close)
            return call

        def state(call):
            return call.control.conn.execute(
                "SELECT block_state FROM card_controls"
            ).fetchone()[0]

        def verify(call):
            assert (
                call.step(call.cursor, "turn", "Permanently block my debit card")[
                    "kind"
                ]
                == "verify"
            )
            assert (
                call.step(call.cursor, "verify", entries[0]["code"].get_secret_value())[
                    "kind"
                ]
                == "confirm"
            )

        first, second = start(), start()
        assert first.ids["customer_id"] != second.ids["customer_id"]
        verify(first)
        verify(second)
        cursor = first.cursor
        with pytest.raises(Stale):
            second.step(cursor, "confirm")
        assert not verifier.authenticated(
            second.control.conn, key, *first.ids.values(), first.proof
        )
        assert first.step(cursor, "confirm")["kind"] == "applied"
        assert state(first) == "PERMANENT"
        assert state(second) == "UNBLOCKED"
        second.control.conn.execute("UPDATE verified_call SET expires_at=now()")
        assert second.step(second.cursor, "confirm")["kind"] != "applied"
        assert state(second) == "UNBLOCKED"
        first.close()
        first.control.conn.close()
        fresh = start()
        assert state(fresh) == "UNBLOCKED" and fresh.proof is None
        with pytest.raises(Stale):
            fresh.step(cursor, "confirm")
        verify(fresh)
        assert db.execute("SELECT count(*) FROM verified_call").fetchone() == (0,)
