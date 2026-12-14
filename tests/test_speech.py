from concurrent.futures import ThreadPoolExecutor

import pytest

from voice.cloud import reserve, session, ssml
from voice.providers import language


def test_concurrent_caps(tmp_path, monkeypatch):
    path = tmp_path / "ledger"

    def try_call(_):
        try:
            reserve(15, path=path)
            return 1
        except RuntimeError:
            return 0

    with ThreadPoolExecutor(5) as pool:
        assert sum(pool.map(try_call, range(26))) == 6
    with pytest.raises(RuntimeError):
        reserve(15, path=path, live=True, start=True)
    assert reserve(30, path=path, live=True)["live_seconds"] == 60
    with pytest.raises(RuntimeError):
        reserve(1, path=path, live=True)
    with pytest.raises(RuntimeError):
        reserve(characters=1, path=path)
    monkeypatch.setenv("CI", "true")
    with pytest.raises(RuntimeError):
        session()


def test_digits_and_language():
    text = ssml("०१२३ & ₹1,23,456")
    assert text.count('interpret-as="digits"') == 2
    assert "०१२३" in text and "123456" in text and "&amp;" in text
    assert language("मेरा balance", {"hi"}) == "hinglish"


def test_scoring_and_strata():
    from pathlib import Path

    from scripts.bench_speech import fixtures, sample
    from scripts.speech_scores import distance, lines, normalise, stats

    assert normalise("ending ०४२७, ₹1,23,456!") == ["ending", "0427", "123456"]
    assert normalise("zero four two seven") == ["0427"]
    assert normalise("शून्य चार दो सात") == ["0427"]
    assert distance("kitten", "sitting") == 3
    assert distance(["a", "big", "dog"], ["a", "dog"]) == 1
    assert stats([1, 2, None, 3, 4]) == {"n": 4, "p50": 2, "p95": 4}

    def strata(rows):
        return {(r["group"], r["language"]) for r in rows}

    assert strata(sample()) == strata(fixtures())
    assert {d["id"] for d in sample()} <= {
        d["id"] for d in lines(Path("bench/results/aws.jsonl"))
    }


def test_caption_redaction():
    from app.live import caption

    assert caption("my balance 0123") == "my balance"
    assert caption("my pin 0123") == ""


def test_spoken_suffix():
    from app.live import spoken_turn

    assert spoken_turn("card ending zero four two seven") == "card ending 0427"
    assert spoken_turn("card ending ०-४-२-७") == "card ending 0427"
    assert spoken_turn("card ending ०४२७") == "card ending 0427"
    assert not spoken_turn("pin ending zero four two seven")
    assert not spoken_turn("card ending 1 2 3 4 5 6")


def test_committed_replay(tmp_path, monkeypatch):
    import json

    from scripts import speech_scores

    original = speech_scores.ROOT
    for path in original.glob("*.jsonl"):
        (tmp_path / path.name).write_bytes(path.read_bytes())
    monkeypatch.setattr(speech_scores, "ROOT", tmp_path)
    result = speech_scores.score()
    assert result == json.loads((original / "summary.json").read_text())
    assert (tmp_path / "comparison.md").read_bytes() == (
        original / "comparison.md"
    ).read_bytes()
    assert result["optimistic"]["local"]["all"]["n"] == 184
    assert result["unverified"]["local"]["all"]["n"] == 3


def test_openai_cap_and_ci(tmp_path, monkeypatch):
    from voice.openai_speech import headers, reserve

    path = tmp_path / "usage"
    assert reserve(24_000 * 60 * 40, 5000, path=path)["minutes"] == 40
    with pytest.raises(RuntimeError):
        reserve(1, path=path)
    with pytest.raises(RuntimeError):
        reserve(characters=1, path=path)
    monkeypatch.setenv("CI", "true")
    with pytest.raises(RuntimeError):
        headers()
