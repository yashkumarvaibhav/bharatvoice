"""Build the approved public index in the application database, never on a call."""

import argparse
import os
from pathlib import Path

import httpx
import psycopg

from dialogue import budget
from dialogue.answers import DIGEST
from kb.chunks import build


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hosted", action="store_true")
    if parser.parse_args().hosted:
        key = os.environ["OPENAI_API_KEY_DEMO"].strip()
        budget.configure_demo(
            Path("/state/demo.sqlite3"),
            int(os.environ["DAILY_CENTS"]),
            int(os.environ["TOTAL_CENTS"]),
        )
    else:
        key = os.environ.get("OPENAI_API_KEY")
        budget.configure_demo(budget.PATH.with_name("07c-guided.sqlite3"), 100, 100)
    if not key:
        raise SystemExit("Missing indexing credential")
    with (
        psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db,
        httpx.Client(
            trust_env=False, headers={"Authorization": "Bearer " + key}
        ) as client,
    ):
        print("SIMULATED KB", DIGEST, "indexed", build(db, client))


if __name__ == "__main__":
    main()
