"""SIMULATED D-054 tests. No network."""

import json

import pytest

from scripts.benchmark.products import read
from voice.openai_speech import MiniSpeech, spoken_labels


def test_optional_fact_and_money_voice(tmp_path, monkeypatch):
    path = tmp_path / "data.jsonl"
    base = {
        "id": "x",
        "language": "hi",
        "question": "test",
        "passages": [],
        "supported": False,
    }
    path.write_text(json.dumps(base))
    assert len(list(read(path))) == 1
    path.write_text(json.dumps(base | {"supported": True, "passages": ["ref"]}))
    with pytest.raises(ValueError):
        list(read(path))
    monkeypatch.delenv("LOCAL_MONEY_VOICE", raising=False)
    assert not MiniSpeech(capped=True).local_reads
    monkeypatch.setenv("LOCAL_MONEY_VOICE", "1")
    assert MiniSpeech(capped=True).local_reads
    assert (
        spoken_labels("Account ending 0123 has ₹3500.")
        == "Account ending 0 1 2 3 has ₹3500."
    )
    assert spoken_labels("खाते 0123 में ₹3500 हैं।") == "खाते 0 1 2 3 में ₹3500 हैं।"
