"""Ephemeral, typed selectors for the compact public evidence directory."""

import re
import secrets
from dataclasses import dataclass, field

from dialogue import answers, bound
from dialogue.queries import Invalid, incremental_ids, incremental_sources, legacy_claim


@dataclass
class Directory:
    version: str = field(default_factory=lambda: answers.DIGEST)
    nonce: str = field(default_factory=lambda: secrets.token_hex(5))
    cells: dict = field(default_factory=dict)
    passages: dict = field(default_factory=dict)

    def assign(self, table, kind, key):
        handle = f"{kind}{len(table) + 1:02}-{self.nonce}"
        table[handle] = key
        return handle

    def render(self, evidence):
        lines = []
        for line in evidence.splitlines():
            match = re.match(r"^\[([^]]+)\] ", line)
            if match and match[1] in answers.approved_passages():
                h = self.assign(self.passages, "P", match[1])
                line = f"[{match[1]}] {h} " + line[match.end() :]
            elif " # " in line:
                pid, _, labels = line.partition(" # ")
                if pid in bound.index()[1]:

                    def cell(m, pid=pid):
                        rid = pid + ":" + m[2]
                        if rid not in bound.index()[0] or rid in incremental_ids():
                            return m[0]
                        return m[1] + self.assign(self.cells, "F", rid)

                    line = pid + " # " + re.sub(r"(^| / )(\d+)(?= )", cell, labels)
            lines.append(line)
        return "\n".join(lines)

    def decode(self, parts):
        if self.version != answers.DIGEST or not answers.approved():
            raise Invalid("evidence")
        for part in parts:
            # Retired financial claims can only trigger a refusal. Strip
            # them before any row checker or streaming renderer sees them.
            if legacy_claim(part):
                part["_requires_query"] = True
                part["claims"] = []
                continue
            if any(
                c.get("row_id") in incremental_ids()
                or c.get("passage_id") in incremental_sources()
                for c in part.get("claims", [])
            ):
                part["_requires_savings"] = True
                part["claims"] = []
                continue
            for claim in part.get("claims", []):
                if "row_id" in claim and "passage_id" in claim:
                    raise Invalid("evidence")
                key = "row_id" if "row_id" in claim else "passage_id"
                table = self.cells if key == "row_id" else self.passages
                handle = claim.get(key)
                if handle in table:
                    claim[key] = table[handle]
                elif handle not in table.values():
                    # Closed compatibility for old recordings: the exact ID
                    # must itself be an enumerated member of this request.
                    raise Invalid("evidence")
                if key == "passage_id" and bound.index()[1].get(claim[key]):
                    raise Invalid("cell")
