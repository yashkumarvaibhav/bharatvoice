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
        assert sum(pool.map(try_call, range(26))) == 23
    assert reserve(60, path=path, live=True)["live_seconds"] == 60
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
