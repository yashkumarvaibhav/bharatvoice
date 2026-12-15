"""Export the reviewed public responses without any test-set input."""

import json

from dialogue.answers import DIGEST, approved
from dialogue.public_cache import entries, render


def manifest():
    if not approved():
        raise ValueError("Unreviewed corpus")
    return {
        "bank": "SIMULATED",
        "sha256": DIGEST,
        "selection": "Organiser public journeys and coverage of recurring published attributes across accounts, deposits, borrowing, cards, transfers and investments. No traffic frequency estimate.",
        "facts": [
            {
                "anchor": key,
                "subject": fact.subject,
                "attribute": fact.attribute,
                "value": fact.value,
                "applicability": fact.qualifiers,
                "sources": [
                    {
                        k: p[k]
                        for k in ("id", "source", "section", "page", "effective_date")
                    }
                    for p in rows
                ],
                "forms": forms,
                "responses": {
                    lang: render(key, lang).text for lang in ("en", "hi", "hinglish")
                },
            }
            for key, (fact, forms, rows) in entries().items()
        ],
    }


if __name__ == "__main__":
    print(json.dumps(manifest(), indent=2, ensure_ascii=False))
