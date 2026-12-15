"""Build the approved public index in the application database, never on a call."""

import os

import httpx
import psycopg

from dialogue import budget
from dialogue.answers import DIGEST
from kb.chunks import build


def main():
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise SystemExit("Set the development OPENAI_API_KEY for indexing")
    budget.configure_demo(budget.PATH.with_name("07c-guided.sqlite3"), 100, 100)
    with (
        psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db,
        httpx.Client(
            trust_env=False, headers={"Authorization": "Bearer " + key}
        ) as client,
    ):
        print("SIMULATED KB", DIGEST, "indexed", build(db, client))


if __name__ == "__main__":
    main()
