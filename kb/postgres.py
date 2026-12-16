"""Hybrid search over approved public evidence. No caller identity or bank queries."""

import os
import re
from collections import Counter
from itertools import zip_longest

import httpx
import psycopg

from dialogue.answers import DIGEST, approved_passages
from kb.chunks import catalogue, content, parent, sections
from kb.hybrid import embed

# A UTF-8 byte is an upper bound on byte-pair tokens. Count serialized evidence,
# including headers, once per distinct parent across all parts.
PACK_BUDGET = 12000
SEMANTIC = """SELECT passage_id FROM kb_chunk WHERE kb_hash=%s AND effective_date IS NULL
           ORDER BY embedding <=> %s::vector LIMIT 48"""
LEXICAL = """SELECT passage_id FROM kb_chunk, to_tsquery('english',%s) q
          WHERE kb_hash=%s AND effective_date IS NULL AND words @@ q
          ORDER BY ts_rank_cd(words,q,32) DESC,position LIMIT 48"""


def fuse(*lists):
    scores = Counter()
    for ids in lists:
        for rank, key in enumerate(ids, 1):
            scores[key] += 1 / (60 + rank)
    return [key for key, _ in scores.most_common()]


def rank(db, query, vector, *, include_rates=False, feedback=()):
    # Legacy packing carries the sheet in its own prefix. Compact packing
    # searches both publications and never issues a paid embedding request.
    lexical_sql, semantic_sql = LEXICAL, SEMANTIC
    if include_rates:
        lexical_sql = LEXICAL.replace(" AND effective_date IS NULL", "")
        semantic_sql = SEMANTIC.replace(" AND effective_date IS NULL", "")
    words = dict.fromkeys(re.findall("[a-z0-9]+", query.lower()))
    lexical = (
        [r[0] for r in db.execute(lexical_sql, (" | ".join(words), DIGEST))]
        if words
        else []
    )
    if feedback:
        # Pseudo-relevance feedback in the existing 512-dimensional space.
        vector = db.execute(
            "SELECT avg(embedding)::text FROM kb_chunk WHERE kb_hash=%s AND passage_id=ANY(%s)",
            (DIGEST, list(dict.fromkeys([*feedback, *lexical[:3]]))),
        ).fetchone()[0]
    semantic = (
        [
            r[0]
            for r in db.execute(
                semantic_sql,
                (DIGEST, vector if isinstance(vector, str) else str(vector.tolist())),
            )
        ]
        if vector is not None
        else []
    )
    return fuse(semantic, lexical)


def pack(rankings, limit=PACK_BUDGET, selected=()):
    seen = set()
    payload = []
    shown = []
    for round_ in [*zip_longest(*selected), *zip_longest(*rankings)]:
        for key in round_:
            row = approved_passages().get(key)
            if not row or row["page"] or parent(row) in seen:
                continue
            seen.add(parent(row))
            rows = sections()[parent(row)]
            block = (
                "# "
                + " > ".join(row["section"])
                + "\n"
                + "\n".join(f"[{p['id']}] {p['text']}" for p in rows)
            )
            size = len(block.encode()) + 1
            if size <= limit:
                payload.append(block)
                limit -= size
                shown.extend(p["id"] for p in rows)
    return "\n".join(payload), shown


def fetch_selected(db, selections):
    anchors = sorted({k for group in selections for k in group if k in catalogue()})
    if not anchors:
        return []
    found = {}
    for key, pid, body in db.execute(
        """SELECT a.passage_id,b.passage_id,b.content FROM kb_chunk a
        JOIN kb_chunk b USING(document,section_path,kb_hash)
        WHERE a.kb_hash=%s AND a.passage_id=ANY(%s)
        ORDER BY a.passage_id,b.position""",
        (DIGEST, anchors),
    ):
        found.setdefault(key, []).append((pid, body))
    # Only pack complete, byte-matching sections from the approved index.
    valid = {
        k
        for k in anchors
        if found.get(k) == [(p["id"], content(p)) for p in sections()[catalogue()[k]]]
    }
    return [[k for k in group if k in valid] for group in selections]


def retrieve(client, queries, selections=()):
    try:
        vectors = embed(client, queries)
    except (ValueError, TimeoutError, httpx.HTTPError):
        vectors = [None] * len(queries)
    with psycopg.connect(
        os.environ["DATABASE_URL"],
        connect_timeout=3,
        options="-c statement_timeout=1500",
    ) as db:
        selected = fetch_selected(db, selections)
        rankings = [rank(db, q, v) for q, v in zip(queries, vectors, strict=True)]
    return pack(rankings, selected=selected)
