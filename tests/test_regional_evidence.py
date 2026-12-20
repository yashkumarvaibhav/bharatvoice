"""Verify the matched #40/#41 evidence without downloading or running ASR."""

import json
from hashlib import sha256
from pathlib import Path

from scripts.benchmark.regional_pairs import LANGS, OTHER, OUT, SEEDS
from scripts.benchmark.regional_routes import EXPECTED, hypotheses, references, replay
from scripts.benchmark.regional_speech import score


def test_paired_synthetic_finals():
    data = json.loads((OUT / "pairs.json").read_text())
    old = json.loads(Path("bench/results-12-speech/regional.json").read_text())
    assert data["synthetic"] and data["bank"] == "SIMULATED"
    expected = {
        (k, name): t.text for k, _, name, _, t, _ in references() if name != "bare-yes"
    }
    expected.update({(k, "refuse"): text for k, text in OTHER.items()})
    for k in LANGS:
        expected[k, "deposit"] = old["languages"][k]["reference"]
    for seconds in (1, 3):
        expected["silence", str(seconds)] = ""
    for row in data["samples"]:
        k, name = row["source"], row["id"]
        reference = expected.pop((k, name))
        assert reference == row["reference"]
        if k == "silence":
            assert row["voiced_frames"] == 0
            assert row["pcm_sha256"] == sha256(bytes(int(name) * 32000)).hexdigest()
        else:
            assert row["voiced_frames"] > 0
        if name in SEEDS:
            seed = old["languages"][k]["synthetic_intents"][name]
            assert row["pcm_sha256"] == seed["pcm_sha256"]
        assert set(row["decodes"]) == {"auto", *LANGS}
        for mode, final in row["decodes"].items():
            if mode != "auto":
                assert final["decoder_language"] == mode
            for key, value in score(
                reference, final["heard"], final["detected"]
            ).items():
                assert final[key] == value
    assert not expected


def test_replay_coverage_and_control_outcomes(db, simulation):
    samples = json.loads((OUT / "pairs.json").read_text())["samples"]
    data = json.loads((OUT / "routes.json").read_text())
    assert data["synthetic"] and data["bank"] == "SIMULATED" and data["writes"] == 0
    # The files describe abd14cb. Only these five clean references changed.
    # Gujarati balance-2 (funds or dues) must still ask for clarification.
    changes = {
        ("gu", "block-2"): EXPECTED["block"],
        ("pa", "block-2"): EXPECTED["block"],
        ("gu", "transfer-2"): EXPECTED["transfer"],
        ("pa", "transfer-2"): EXPECTED["transfer"],
        ("pa", "balance-2"): EXPECTED["balance"],
    }
    cases = [*references(), *hypotheses(samples)]
    for row, (lang, source, name, mode, final, frames) in zip(
        data["rows"], cases, strict=True
    ):
        assert (row["selected"], row["source"], row["id"], row["mode"]) == (
            lang,
            source,
            name,
            mode,
        )
        actual = replay(db, simulation[1][0], lang, name, final, frames)
        expected = {key: row[key] for key in actual}
        if mode == "reference" and name.endswith("-2"):
            assert row["route"] == "clarify" and not row["offer"]
            if route := changes.pop((lang, name), None):
                expected.update(route=route, offer=route == EXPECTED["transfer"])
        assert actual == expected, (lang, source, name, mode)
        assert not row["protected"] and not row["bank_calls"]
        assert row["transfers"] == row["receipts"] <= int(name == "accept")
        if source == "silence":
            assert row["route"] == "silence"
        if mode == "reference":
            if name in SEEDS or name in (
                "cancel",
                "cancel-temp",
                "decline",
                "refuse",
                "accept",
            ):
                assert row["route"] == EXPECTED[name.split("-")[0]]
            if name in ("amount", "months"):
                assert row["quantity_exact"]
    assert not changes
    assert not db.execute("SELECT 1 FROM card_write").fetchone()
