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


@cache
def prose_sections():
    """Index section headings with their text. Never unpack individual table cells."""
    result = []
    for (document, path), rows in sections().items():
        if any(p["page"] or bound.catalogue(p) for p in rows):
            continue
        headings = terms(" ".join(path[1:]))
        body = terms(" ".join(p["text"] for p in rows))
        result.append(
            (
                document,
                path[0],
                headings,
                body,
                rows[0]["id"],
                any(
                    word in path[-1].lower()
                    for word in ("disclaimer", "disclosure", "risk warning")
                ),
            )
        )
    return result


def followup_evidence(packed, recent, caller, limit=2000):
    """Add relevant sibling sections and source disclosures before assigning handles."""
    text, ids = packed
    evidence = approved_passages()
    active = {(p["source"], p["section"][0]) for p in retrieve(recent, limit=4)}
    docs = {evidence[pid]["source"] for pid in ids}
    wanted = terms(caller)
    ranked = []
    for doc, topic, headings, body, pid, disclosure in prose_sections():
        if pid in ids or doc not in docs:
            continue
        relevance = (
            len(wanted & headings) * 3 + len(wanted & body)
            if (doc, topic) in active
            else 0
        )
        if disclosure or relevance:
            ranked.append((int(disclosure), relevance, pid))
    for _, _, pid in sorted(ranked, reverse=True):
        rows = sections()[parent(evidence[pid])]
        block = (
            "\n# "
            + " > ".join(rows[0]["section"])
            + "\n"
            + "\n".join(f"[{p['id']}] {p['text']}" for p in rows)
        )
        size = len(block.encode())
        if size <= limit:
            text += block
            ids.extend(p["id"] for p in rows)
            limit -= size
    return text, ids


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
        if data.get("followup"):
            # Show the active offer and applicable cells before older context.
            rankings.extend([seeds[:8], local, hybrid])
        else:
            rankings.extend([local, hybrid, seeds[:8]])
    if recent:
        rankings.append([p["id"] for p in retrieve(recent, limit=4)])
    packed = pack(rankings)
    return (
        followup_evidence(packed, recent, data["caller"])
        if recent and "query_state" in data
        else packed
    )


def retrieve_compact(dsn, data):
    try:
        with psycopg.connect(
            dsn, connect_timeout=3, options="-c statement_timeout=2000"
        ) as db:
            check_index(db)
            return search(db, data)
    except psycopg.Error:
        raise ValueError("Compact index unavailable") from None


def missing_fact(span, ids, frame):
    """Only search for a specific absent topic. An unsupported combination
    in a visible tariff or a local arithmetic question is not a search miss.
    """
    from dialogue.cache_writer import public_only
    from dialogue.calculation import requested
    from dialogue.questions import ACTION, PRIVATE, URGENT
    from dialogue.refusals import forbidden
    from dialogue.routing import ACCOUNT_DATA
    from kb.retrieve import canonical

    if (
        not public_only(span, planning=True)
        or forbidden(span)
        or any(r.search(span) for r in (ACTION, PRIVATE, URGENT, ACCOUNT_DATA))
        or requested(span)
    ):
        return None
    if not ids:
        return None
    context = " ".join(
        str(v)
        for k in (
            "products",
            "variants",
            "channel",
            "currency",
            "residency",
            "direction",
            "size",
            "customer_category",
        )
        for v in frame.get(k, [])
    )
    query = canonical(context + " " + span)
    targets = set(tariffs(query, frame))
    if targets and targets.intersection(ids):
        return None
    terms_requested = (
        terms(span)
        - terms(context)
        - {
            "please",
            "exact",
            "know",
            "tell",
            "want",
            "get",
            "give",
            "about",
            "detail",
            "could",
            "would",
            "also",
            "that",
            "this",
            "then",
            "does",
            "charge",
            "fee",
            "rate",
            "information",
            "any",
        }
    )
    vocabulary = set().union(
        *(
            terms(" ".join(p["section"]) + " " + p["text"])
            for pid in ids
            if (p := approved_passages().get(pid))
        )
    )
    if not (terms_requested - vocabulary or targets):
        return None
    if not (context.strip() or len(terms_requested) > 1):
        return None
    return query


def recover_compact(model, query, seen, deadline):
    """One query vector and a bounded read of unseen approved sections."""
    from time import monotonic

    from dialogue.cache_writer import client_for
    from kb.hybrid import embed

    if deadline - monotonic() < 3:
        raise TimeoutError
    with client_for(model, "openai") as client:
        sample = {"stage": "embedding", "recovery": True}
        model.samples.append(sample)
        vector = embed(client, [query], sample=sample)[0]
    if deadline - monotonic() < 1.5:
        raise TimeoutError
    with psycopg.connect(
        model.kb_dsn, connect_timeout=1, options="-c statement_timeout=350"
    ) as db:
        check_index(db)
        ranked = rank(db, " ".join(sorted(terms(query))), vector, include_rates=True)
    return pack([[p for p in ranked if p not in seen]], limit=8000)
