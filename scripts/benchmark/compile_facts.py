"""Compile every organiser passage once, without question or evaluation inputs."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from dialogue.answers import DIGEST, approved, approved_passages
from dialogue.writer import S, closed, completion
from kb.facets import slab
from kb.facts import PATH, VERSION, fact, validate
from kb.pack import evidence
from kb.retrieve import UNSAFE, body
from scripts.benchmark.compare_writers import client
from scripts.benchmark.d060 import OUT, SCRATCH, configure, usage
from scripts.benchmark.multilingual import development_headers

EXTRACT = """Index the supplied public banking passages. Each line starts with an id. For each standalone assertion output id, variant, attribute, condition and value. All fields except id must be exact contiguous English substrings copied from that passage or its heading, case sensitive. Value must be from the passage body, including units. Attribute is the shortest exact phrase describing the fact. A condition is the exact phrase limiting applicability, or empty. Variant is the product subtype, or empty. Omit purely introductory or ambiguous fragments. No inference, no paraphrases, no dates or arithmetic added."""
SCHEMA = closed(
    items={
        "type": "array",
        "items": closed(id=S, variant=S, attribute=S, condition=S, value=S),
    }
)


def extract(batch):
    i, rows = batch
    path = SCRATCH / f"extraction-{i}.json"
    if not path.exists():
        model = client()
        model.writer_model = "gpt-6-luna"
        data = {
            "language": "English",
            "question": "Index these passages",
            "rows": [evidence(p) for p in rows],
        }
        result = completion(model, "extract", EXTRACT, data, SCHEMA, 2400)
        path.write_text(json.dumps(result, ensure_ascii=False))
    return json.loads(path.read_text())["items"]


def structure(p):
    """Return deterministic named columns, including their literal row selectors."""
    cells = [c.strip() for c in body(p).split("|")]
    if len(cells) < 2:
        return
    path = p["section"]
    labels = [c.strip() for c in path[-1].split("|")]
    if slab(p):
        for label, value in zip(labels[1:], cells[1:], strict=True):
            if value in {"-", ""}:
                continue
            conditions = {"tenure": cells[0], "category": label, "residency": path[0]}
            if "senior" in label.lower():
                conditions["amount"] = labels[1]
            else:
                conditions["amount"] = label
            yield fact(p, path[0], value, conditions, label)
    elif all("=" in c for c in cells):
        name = cells[0].split("=", 1)[1].strip()
        for cell in cells[1:]:
            attr, value = map(str.strip, cell.split("=", 1))
            yield fact(p, attr, value, {"row": name}, name)
    elif len(labels) == len(cells) - 1 and len(cells) >= 3:
        for label, value in zip(labels, cells[1:], strict=True):
            yield fact(p, label, value, {"row": cells[0], "column": label}, cells[0])
    elif p["page"] and len(cells) == 2:
        yield fact(p, path[-1], cells[1], {"row": cells[0]}, cells[0])
        # Expand compact "A, B and C: rate" schedules without splitting
        # decimal amounts, tenure bands or annual/monthly pairs.
        if len(re.findall(r":\s*(?:[\d.]+%|NIL)", cells[1])) >= 2 and "(" not in re.sub(
            r"\(NRI\)", "", cells[1]
        ):
            for match in re.finditer(r"([^:]+):\s*([\d.]+%|NIL)", cells[1]):
                for name in re.split(r",| and | & ", match[1]):
                    if name.strip():
                        yield fact(
                            p,
                            cells[0],
                            match[2],
                            {"variant": name.strip()},
                            name.strip(),
                        )
        for match in re.finditer(
            r"(?:^|\. )([A-Za-z -]+): (\d+(?:\.\d+)?% of [A-Za-z ]+)", cells[1]
        ):
            yield fact(p, match[1], match[2], {"variant": cells[0]}, cells[0])


def compile_table(paid):
    if not approved():
        raise ValueError("Unapproved corpus")
    accepted = []
    rejected = []
    prose = []

    def store(p, row):
        reason = validate(row, p)
        if reason:
            rejected.append({"id": p["id"], "reason": reason, "proposal": row})
        else:
            accepted.append(row)

    for p in approved_passages().values():
        if (
            UNSAFE.search(" ".join([p["text"], *p["section"]]))
            or not p["text"]
            or p["text"] in p["section"]
            or p["text"].endswith(":")
        ):
            rejected.append({"id": p["id"], "reason": "excluded_or_heading"})
            continue
        rows = list(structure(p))
        if rows:
            for row in rows:
                store(p, row)
        else:
            prose.append(p)
    batches = list(enumerate([prose[i : i + 18] for i in range(0, len(prose), 18)]))
    if not paid and any(
        not (SCRATCH / f"extraction-{i}.json").exists() for i, _ in batches
    ):
        raise SystemExit("Missing local extraction checkpoints")
    with (
        patch("dialogue.llm.headers", development_headers),
        ThreadPoolExecutor(6) as pool,
    ):
        for (_, batch), items in zip(batches, pool.map(extract, batches), strict=True):
            sources = {p["id"]: p for p in batch}
            seen = set()
            for item in items:
                if item["id"] not in sources:
                    rejected.append({"id": item["id"], "reason": "unknown_id"})
                    continue
                p = sources[item["id"]]
                seen.add(item["id"])
                cond = {"applicability": item["condition"]} if item["condition"] else {}
                store(
                    p, fact(p, item["attribute"], item["value"], cond, item["variant"])
                )
            rejected.extend(
                {"id": k, "reason": "no_proposal"} for k in sources if k not in seen
            )
    # Independent list parser. Retain every failed model proposal for
    # review, even if the list grammar also yielded a valid field.
    group = []
    for p in approved_passages().values():
        if (
            re.fullmatch(r"[A-Z]{3}", p["text"])
            and len(p["section"]) > 1
            and not UNSAFE.search(p["text"])
        ):
            group.append(p)
            continue
        if len(group) > 1 and all(x["section"] == group[0]["section"] for x in group):
            for member in group:
                name = member["section"][-2]
                store(
                    member,
                    fact(
                        member,
                        member["section"][-1],
                        member["text"],
                        {"list": name},
                        name,
                    ),
                )
        group = []
    for path, data in [
        (PATH, {"facts": accepted}),
        (OUT / "review-list.json", {"review": rejected}),
    ]:
        path.write_text(
            json.dumps(
                {"version": VERSION, "kb_sha256": DIGEST, **data},
                ensure_ascii=False,
                indent=1,
            )
            + "\n"
        )
    print(len(accepted), len(rejected))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", action="store_true")
    args = parser.parse_args()
    configure()
    try:
        compile_table(args.paid)
    finally:
        usage()
