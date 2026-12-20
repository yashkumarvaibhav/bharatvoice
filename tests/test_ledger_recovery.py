"""SIMULATED spend only. Never connect to a speech or writer provider."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from app.serve import SafeLog
from dialogue import budget
from voice import speech_usage


@pytest.fixture(autouse=True)
def local(tmp_path, monkeypatch):
    for name in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(budget, "PATH", tmp_path / "demo.sqlite3")
    monkeypatch.setattr(budget, "DEMO_CAPS", (100_000_000, 150_000_000))
    monkeypatch.setattr(speech_usage, "PATH", tmp_path / "02d.sqlite3")


def backups(path):
    return list(path.parent.glob(path.name + ".damaged-*Z"))


def check(path):
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]


@pytest.mark.parametrize("module", [speech_usage, budget])
@pytest.mark.parametrize(
    "damage",
    ["garbage", "truncated", "short", "tail", "empty", "quick_check", "healthy"],
)
def test_recovery(module, damage, caplog):
    path = module.PATH
    speech = module is speech_usage
    cost = 144_000_000 if speech else 80_000_000
    if damage == "garbage":
        path.write_bytes(b"never log this content")
        cost = speech_usage.CAPS["gnani"] // 2 if speech else budget.DEMO_CAPS[0] // 2
    else:
        if speech:
            speech_usage.reserve("gnani", "tts", 80)
        else:
            budget.reserve("openai", "writer", cost)
        if damage == "truncated":
            path.write_bytes(path.read_bytes()[:4096])
        elif damage == "short":
            path.write_bytes(b"S")
        elif damage == "tail":
            path.write_bytes(path.read_bytes()[:-1])
        elif damage == "empty":
            path.write_bytes(b"")
        elif damage == "quick_check":
            # Readable spend, failing check, no checkpoint to fall back to.
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE bad(n INTEGER CHECK(n>0))")
                db.execute("PRAGMA ignore_check_constraints=ON")
                db.execute("INSERT INTO bad VALUES(-1)")
                db.execute("PRAGMA ignore_check_constraints=OFF")
                assert db.execute("PRAGMA quick_check").fetchone() != ("ok",)
            path.with_name(path.name + ".lock").unlink()
    original = path.read_bytes()
    inode = path.stat().st_ino
    if speech:
        assert speech_usage.usage()["nano_totals"]["gnani"] == cost
    else:
        budget.configure_demo(path, 10, 15)
        assert sum(row[3] for row in budget.totals()) == cost
    check(path)
    if damage == "healthy":
        assert not backups(path)
        assert path.read_bytes() == original and path.stat().st_ino == inode
        assert not caplog.records
        return

    (saved,) = backups(path)
    assert saved.read_bytes() == original
    (record,) = caplog.records
    assert "recovered" in SafeLog().format(record)
    assert "never log" not in caplog.text and str(path) not in caplog.text
    if speech:
        speech_usage.reserve("gnani", "tts", 1)
        with pytest.raises(budget.Limit):
            speech_usage.reserve(
                "gnani", "tts", speech_usage.CAPS["gnani"] // 1_800_000
            )
    else:
        budget.reserve("openai", "writer", 1)
        with pytest.raises(budget.Limit):
            budget.check_available(budget.DEMO_CAPS[0] - cost)


def test_attached_repair_preserves_both_caps_and_rejects_stale_receipts():
    old = budget.reserve("meta", "writer", 70_000_000)
    with budget.ledger() as db:
        db.execute("UPDATE charges SET day=date('now','-1 day')")
    old_asr = speech_usage.reserve("openai", "asr", 32000)
    held = speech_usage.price("openai", "asr", 32000)
    for path in (budget.PATH, speech_usage.PATH):
        path.write_bytes(b"garbage")
    # The attached ledger must be checked before ATTACH, even on refusal.
    with pytest.raises(budget.Limit):
        speech_usage.reserve("openai", "tts", 800)
    for path in (budget.PATH, speech_usage.PATH):
        assert len(backups(path)) == 1
        check(path)
    speech_usage.reserve("openai", "tts", 1)
    assert not budget.release(old)
    assert budget.settle(old, 1, 1) is None
    speech_usage.finish_asr(old_asr, 1024)
    assert speech_usage.usage()["nano_totals"]["openai"] == held + 10_000_000
    budget.check_available(70_000_000 - held)
    with pytest.raises(budget.Limit):
        budget.check_available(70_000_001 - held)


def test_historical_ledger(monkeypatch):
    monkeypatch.setattr(budget, "DEMO_CAPS", None)
    budget.PATH.write_bytes(b"not a database")
    assert {r[0]: r[3] for r in budget.totals()} == {
        p: n // 2 for p, n in budget.CAPS.items()
    }
    budget.reserve("meta", "writer", budget.CAPS["meta"] // 2)
    with pytest.raises(RuntimeError):
        budget.reserve("meta", "writer", 1)


def test_competing_recoveries_keep_one_budget():
    budget.PATH.write_bytes(b"not a database")

    def attempt(_):
        try:
            budget.reserve("openai", "writer", 10_000_000)
            return True
        except budget.Limit:
            return False

    with ThreadPoolExecutor(6) as pool:
        assert sum(pool.map(attempt, range(12))) == 5
    assert len(backups(budget.PATH)) == 1
    assert sum(row[3] for row in budget.totals()) == 100_000_000


def test_transaction_error_never_quarantines_healthy_file():
    budget.check_available(1)
    with pytest.raises(sqlite3.OperationalError), budget.ledger() as db:
        db.execute("SELECT * FROM nonexistent")
    assert not backups(budget.PATH)
