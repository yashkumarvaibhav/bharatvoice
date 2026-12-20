"""Serialize SQLite replacement with all users of the two local spend ledgers."""

import fcntl
import json
import logging
import os
import re
import sqlite3
from collections.abc import Callable
from contextlib import ExitStack, closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Ledger:
    path: Path
    table: str
    group: str
    create: Callable
    restore: Callable

    def spend(self, db, schema="main"):
        return dict(
            db.execute(
                f"SELECT {self.group}, SUM(cost) FROM {schema}.{self.table} GROUP BY {self.group}"
            )
        )

    def prepare(self, checkpoint):
        # SQLite can treat a very short file as new, or zero-fill a short
        # final page. All supported page sizes are multiples of 512 bytes.
        size = self.path.stat().st_size if self.path.exists() else None
        if size is None or (size and size % 512 == 0 and os.access(self.path, os.R_OK)):
            try:
                with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
                    db.execute("BEGIN IMMEDIATE")
                    page_size = db.execute("PRAGMA page_size").fetchone()[0]
                    if (size is None or size % page_size == 0) and db.execute(
                        "PRAGMA quick_check(1)"
                    ).fetchall() == [("ok",)]:
                        self.create(db)
                        return
            except sqlite3.DatabaseError as exc:
                # Busy, disk full, I/O failures and SQL errors are not proof of damage.
                if exc.sqlite_errorcode & 255 not in (
                    sqlite3.SQLITE_CORRUPT,
                    sqlite3.SQLITE_NOTADB,
                ):
                    raise
        self.rebuild(checkpoint)

    def valid(self, spend):
        # Both damaged SQLite pages and interrupted checkpoint writes are untrusted.
        return isinstance(spend, dict) and all(
            isinstance(key, str)
            and re.fullmatch(
                r"\d{4}-\d{2}-\d{2}"
                if self.group == "day"
                else r"gnani|openai|bedrock|meta",
                key,
            )
            and type(cost) is int
            and 0 <= cost < 2**63
            for key, cost in spend.items()
        )

    def rebuild(self, checkpoint):
        # A bad index or unrelated page can leave the spend table readable.
        try:
            with closing(sqlite3.connect(self.path, timeout=10)) as db:
                spend = self.spend(db)
        except sqlite3.DatabaseError:
            spend = None
        try:
            last = json.loads(checkpoint.read())
        except ValueError:
            last = None
        if not self.valid(spend):
            spend = {}
        if self.valid(last):
            # Truncation can return a plausible partial sum.
            for key, cost in last.items():
                spend[key] = max(spend.get(key, 0), cost)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        backup = self.path.with_name(f"{self.path.name}.damaged-{stamp}")
        with TemporaryDirectory(dir=self.path.parent) as directory:
            fresh = Path(directory) / "ledger"
            with closing(sqlite3.connect(fresh)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                self.create(db)
                self.restore(db, spend)
            # Keep the old inode until the seeded replacement is committed.
            # No SQLite handle may be open across the atomic switch.
            backup.hardlink_to(self.path)
            for suffix in ("-journal", "-wal", "-shm"):
                sidecar = Path(str(self.path) + suffix)
                if sidecar.exists():
                    sidecar.rename(str(backup) + suffix)
            fresh.replace(self.path)
        LOG.warning(
            "Recovered damaged spend ledger", extra={"ledger_table": self.table}
        )


@contextmanager
def transaction(primary, attached=None):
    # SQLite locks follow the inode, so they alone cannot protect rename.
    # Lock stable siblings in path order, including the demo ATTACH path.
    files = [primary, attached] if attached else [primary]
    with ExitStack() as stack:
        locks = {}
        if attached and attached.path == primary.path:
            raise ValueError("Ledger paths must be distinct")
        for item in sorted(files, key=lambda f: f.path):
            path = item.path
            path.parent.mkdir(parents=True, exist_ok=True)
            lock = stack.enter_context(path.with_name(path.name + ".lock").open("a+b"))
            fcntl.flock(lock, fcntl.LOCK_EX)
            lock.seek(0)
            locks[path] = lock
            item.prepare(lock)

        with closing(sqlite3.connect(primary.path, timeout=10)) as db, db:
            if attached:
                db.execute("ATTACH DATABASE ? AS demo", (str(attached.path),))
            db.execute("BEGIN IMMEDIATE")
            yield db
            snapshots = [primary.spend(db)]
            if attached:
                snapshots.append(attached.spend(db, "demo"))

        # Only committed totals, grouped by UTC day or provider. No call data.
        for item, spend in zip(files, snapshots, strict=True):
            lock = locks[item.path]
            encoded = json.dumps(spend).encode()
            lock.seek(0)
            if lock.read() != encoded:
                lock.truncate(0)
                lock.write(encoded)
                lock.flush()
