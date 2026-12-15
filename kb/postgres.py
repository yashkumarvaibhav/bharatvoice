"""Hybrid search over approved public evidence. No caller identity or bank queries."""

import os
import re
from collections import Counter
from itertools import zip_longest

import httpx
import psycopg

from dialogue.answers import DIGEST, approved_passages
from kb.chunks import parent, sections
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


def rank(db, query, vector):
    words = dict.fromkeys(re.findall("[a-z0-9]+", query.lower()))
    lexical = (
        [r[0] for r in db.execute(LEXICAL, (" | ".join(words), DIGEST))]
        if words
        else []
    )
    semantic = (
        [r[0] for r in db.execute(SEMANTIC, (DIGEST, str(vector.tolist())))]
        if vector is not None
        else []
    )
    return fuse(semantic, lexical)


def pack(rankings, limit=PACK_BUDGET):
    seen = set()
    payload = []
    shown = []
    for round_ in zip_longest(*rankings):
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


def retrieve(client, queries):
    try:
        vectors = embed(client, queries)
    except (ValueError, TimeoutError, httpx.HTTPError):
        vectors = [None] * len(queries)
    with psycopg.connect(
        os.environ["DATABASE_URL"],
        connect_timeout=3,
        options="-c statement_timeout=1500",
    ) as db:
        rankings = [rank(db, q, v) for q, v in zip(queries, vectors, strict=True)]
    return pack(rankings)
