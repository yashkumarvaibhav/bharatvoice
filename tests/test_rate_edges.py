import json
from pathlib import Path

from scripts.benchmark.rate_edges import run


def test_all_publication_edges():
    assert run() == json.loads(Path("bench/results-07h/edges.json").read_text())
