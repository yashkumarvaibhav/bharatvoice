import os

import numpy as np
import psycopg
import pytest

from dialogue.answers import DIGEST, approved_passages
from kb import chunks
from kb.postgres import fetch_selected, fuse, pack, rank


def test_rrf_and_section_budget():
    assert fuse(["a", "b"], ["c", "b"])[0] == "b"
    p = approved_passages()["assets-p9"]
    text, ids = pack([[p["id"]], [p["id"]]])
    assert ids == [r["id"] for r in chunks.sections()[chunks.parent(p)]]
    assert pack([[p["id"]]], len(text.encode()) - 1) == ("", [])
    assert "Senior citizen" in chunks.content(approved_passages()["rates-2-0-10"])


def test_pg_index(monkeypatch):
    if not os.getenv("DATABASE_URL"):
        pytest.skip("requires PostgreSQL")
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        if not db.execute(
            "select 1 from pg_available_extensions where name='vector'"
        ).fetchone() and not os.getenv("CI"):
            pytest.skip("pgvector unavailable")
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
        db.execute("CREATE SCHEMA test_public_kb")
        db.execute("SET LOCAL search_path=test_public_kb,public")
        calls = []

        def embed(_, texts):
            calls.append(len(texts))
            return np.ones((len(texts), 512), dtype=np.float32)

        monkeypatch.setattr(chunks, "embed", embed)
        n = len(approved_passages())
        assert chunks.build(db, None) == n
        assert chunks.build(db, None) == 0 and sum(calls) == n
        assert rank(db, "personal loan tenure", np.ones(512))
        assert rank(db, "personal loan tenure", None)
        selected = fetch_selected(db, [["assets-p8", "unknown"]])
        assert selected == [["assets-p8"]]
        _, ids = pack([["assets-p0", "assets-p9"]], selected=selected)
        assert ids[:2] == ["assets-p8", "assets-p9"] and ids.count("assets-p9") == 1
        db.execute("UPDATE kb_chunk SET kb_hash='stale'")
        assert fetch_selected(db, selected) == [[]]
        assert not rank(db, "loan", None)
        assert chunks.build(db, None) == n
        assert db.execute(
            "SELECT count(*) FROM kb_chunk WHERE kb_hash=%s", (DIGEST,)
        ).fetchone() == (n,)
        db.rollback()
