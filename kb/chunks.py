"""One source-aligned chunk per paragraph or table row, with inherited headings."""

from collections import defaultdict
from functools import cache
from pathlib import Path

from dialogue.answers import DIGEST, approved, approved_passages
from kb.hybrid import embed
from kb.retrieve import UNSAFE

DDL = Path(__file__).resolve().parents[1] / "db/kb.sql"


def parent(p):
    return p["source"], tuple(p["section"])


def content(p):
    return " > ".join(p["section"]) + " :: " + p["text"].replace("\n", " ")


def line(p):
    return f"[{p['id']}] " + content(p)


@cache
def sections():
    groups = defaultdict(list)
    for p in approved_passages().values():
        groups[parent(p)].append(p)
    return dict(groups)


def build(db, client):
    """Serialize builders. Readers retain their previous snapshot until commit."""
    if not approved():
        raise ValueError("Unapproved corpus")
    rows = list(approved_passages().values())
    with db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(7063)")
        db.execute(DDL.read_text())
        if db.execute(
            "SELECT count(*),count(*) FILTER (WHERE kb_hash=%s) FROM kb_chunk",
            (DIGEST,),
        ).fetchone() == (len(rows), len(rows)):
            return 0
        vectors = []
        for offset in range(0, len(rows), 128):
            batch = [UNSAFE.sub(" ", content(p)) for p in rows[offset : offset + 128]]
            vectors.extend(embed(client, batch))
        db.execute("DELETE FROM kb_chunk")
        with db.cursor().copy(
            """COPY kb_chunk(passage_id,document,section_path,product_family,effective_date,kb_hash,position,content,embedding) FROM STDIN"""
        ) as copy:
            for pos, (p, v) in enumerate(zip(rows, vectors, strict=True)):
                copy.write_row(
                    (
                        p["id"],
                        p["source"],
                        p["section"],
                        p["section"][0],
                        p["effective_date"],
                        DIGEST,
                        pos,
                        content(p),
                        str(v.tolist()),
                    )
                )
        db.execute("ANALYZE kb_chunk")
    return len(rows)


@cache
def catalogue():
    """The first pinned passage is a stable anchor within each corpus version."""
    return {
        rows[0]["id"]: key for key, rows in sections().items() if not rows[0]["page"]
    }
