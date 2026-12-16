"""SIMULATED compact evidence, without provider calls or customer records."""

from functools import cache
from itertools import zip_longest

import psycopg

from dialogue import bound
from dialogue.answers import DIGEST, approved_passages
from dialogue.questions import split
from kb.chunks import parent, sections
from kb.postgres import rank
from kb.rate_table import key
from kb.retrieve import retrieve, terms


def check_index(db):
    count = db.execute(
        "SELECT count(*) FROM kb_chunk WHERE kb_hash=%s", (DIGEST,)
    ).fetchone()[0]
    if count != len(approved_passages()):
        raise ValueError("Missing or stale public index")


@cache
def descriptors():
    return [
        (
            r,
            terms(
                " ".join(
                    [
                        r["product"],
                        r["variant"],
                        r["attribute"],
                        *map(str, r["conditions"].values()),
                    ]
                )
            ),
        )
        for r in bound.index()[0].values()
    ]


def tariffs(query, frame):
    wanted = terms(query)
    attrs = bound.intent_attributes(query)
    ranked = {}
    for row, tags in descriptors():
        hits = wanted & tags
        if not hits or not bound.applicable(row, frame):
            continue
        match = row["product"] in frame.get("products", [])
        exact = bool(row["variant"]) and key(row["variant"]) in frame.get(
            "variants", []
        )
        attribute = row["attribute"] in attrs
        score = len(hits) + 4 * match + 6 * exact + 3 * attribute
        if exact and row["effective_date"]:
            score += 2
        if score < 3:
            continue
        pid = row["source_passages"][0]
        ranked[pid] = max(score, ranked.get(pid, 0))
    return sorted(ranked, key=ranked.get, reverse=True)


@cache
def group(pid):
    # Preserve whole section siblings (including waivers), linked headers and
    # contradictory cells. Never truncate a rate group to fit the byte limit.
    source = approved_passages()
    pending = [parent(source[pid])]
    groups = {}
    while pending:
        k = pending.pop()
        if k in groups:
            continue
        rows = sections()[k]
        groups[k] = rows
        for p in rows:
            for row in bound.index()[1].get(p["id"], []):
                peers = bound.contradictions().get(bound.identity(row), [row])
                pending.extend(
                    parent(source[i]) for peer in peers for i in peer["source_passages"]
                )
    return groups


def pack(rankings, limit=12500):
    seen = set()
    ids = []
    directory = []
    bodies = []
    for batch in zip_longest(*rankings):
        for pid in batch:
            if (
                not pid
                or pid not in approved_passages()
                or parent(approved_passages()[pid]) in seen
            ):
                continue
            extra = {k: g for k, g in group(pid).items() if k not in seen}
            cells = []
            blocks = []
            for (_, path), rows in extra.items():
                blocks.append("# " + " > ".join(path))
                for p in rows:
                    if label := bound.catalogue(p):
                        cells.append(p["id"] + label)
                    blocks.append(f"[{p['id']}] {p['text']}")
            cost = sum(len(s.encode()) + 1 for s in cells + blocks)
            if cost > limit:
                continue
            limit -= cost
            seen.update(extra)
            directory.extend(cells)
            bodies.extend(blocks)
            ids.extend(p["id"] for rows in extra.values() for p in rows)
    if not ids:
        raise ValueError("No compact evidence")
    return "\n".join([*directory, "KNOWLEDGE BASE:", *bodies]), ids


def search(db, data):
    frame = data["conditions"]
    context = " ".join(
        str(value)
        for k in (
            "products",
            "variants",
            "residency",
            "channel",
            "currency",
            "partners",
        )
        for value in frame.get(k, [])
    )
    # A change of variant, direction or product can preserve the requested
    # attribute even when the router doesn't classify the turn as a fragment.
    recent = " ".join(q for q, _ in data["history"][-2:])
    rankings = []
    for span in split(data["caller"])[:12]:
        query = (span.text + " " + context).strip()
        extra = {
            "परिवार": "family",
            "सदस्य": "member",
            "औसत": "average",
            "नियम": "rules",
            "खर्च": "cost",
            "जुर्माना": "penalty",
            "छूट": "waiver",
            "वार्षिक": "annual",
        }
        query += " " + " ".join(en for hi, en in extra.items() if hi in query)
        local = [p["id"] for p in retrieve(query, limit=24)]
        seeds = tariffs(query + " " + recent, frame)
        tokens = " ".join(sorted(terms(query)))
        hybrid = rank(
            db, tokens, None, include_rates=True, feedback=local[:4] or seeds[:4]
        )
        # Interleave complementary rankings per part, skipping repeated parents.
        rankings.extend([local, hybrid, seeds[:8]])
    if recent:
        rankings.append([p["id"] for p in retrieve(recent, limit=4)])
    return pack(rankings)


def retrieve_compact(dsn, data):
    try:
        with psycopg.connect(
            dsn, connect_timeout=3, options="-c statement_timeout=2000"
        ) as db:
            check_index(db)
            return search(db, data)
    except psycopg.Error:
        raise ValueError("Compact index unavailable") from None
