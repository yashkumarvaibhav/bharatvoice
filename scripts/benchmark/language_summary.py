"""Offline reconciliation of 10a SIMULATED evidence. No keys or ledgers needed."""

from app.languages import REGIONAL
from dialogue.answers import approved_passages, grounded_numbers
from dialogue.indic.translation import NUMBER
from dialogue.indic_numbers import digits
from scripts.benchmark.indic_journeys import JOURNEYS
from scripts.benchmark.indic_public import CASES
from scripts.benchmark.languages import figures, rows
from scripts.speech_scores import distance, normalise, stats


def build():
    pilot, public, journeys, judge, speech = map(
        rows, ("pilot", "public", "journeys", "judge", "speech")
    )
    expected = {k + f"-kb{i:02}" for k in REGIONAL for i in range(1, len(CASES) + 1)}
    bank = {k + "-" + name for k in REGIONAL for name in JOURNEYS}
    untested = sorted(
        (expected | bank | {k + "-pilot" for k in REGIONAL})
        - {
            key
            for key, row in (pilot | public | journeys).items()
            if row["status"] == "completed"
        }
    )
    result = {
        "bank": "SIMULATED",
        "synthetic_speech": True,
        "unevaluated": untested,
        "languages": {},
    }

    def spend(records):
        total = 0
        for row in records.values():
            assert row["nano"] == sum(
                c.get("nano", c.get("cost")) for c in row["charges"]
            )
            total += row["nano"]
        return total

    for k in REGIONAL:

        def subset(data, lang=k):
            return {key: row for key, row in data.items() if key.split("-")[0] == lang}

        attempts = subset(public)
        controls = subset(journeys)
        sample = speech.get(k, {})
        if "wer" in sample:
            reference = normalise(sample["reference"])
            assert sample["edits"] == distance(reference, normalise(sample["heard"]))
            assert sample["words"] == len(reference) and sample["wer"] == sample[
                "edits"
            ] / len(reference)
        checked = {}
        flags = []
        numeric_flags = []
        digit_flags = []
        for key, row in attempts.items():
            if key in untested:
                continue
            passages = [approved_passages()[s] for s in row["sources"]]
            unmatched = figures(row["reply"], k, passages)
            assert unmatched == row["wrong_figures"]
            if unmatched:
                numeric_flags.extend(unmatched)
            digit_flags.extend(
                n
                for n in NUMBER.findall(digits(row["reply"]))
                if not any(grounded_numbers(n, [s]) for s in passages)
            )
            verdict = judge.get(key, {})
            if verdict.get("grade"):
                checked[key] = (
                    verdict["grade"] == "full"
                    and bool(passages)
                    and not unmatched
                    and row["language"] == k
                )
            if not checked.get(key):
                flags.append(key)
        result["languages"][k] = {
            "kb_pass": sum(checked.values()),
            "graded": len(checked),
            "unmatched_digits": len(digit_flags),
            "figure_flags_including_words": len(numeric_flags),
            "flags": flags,
            "typed_ms": stats(
                [x["ms"] for key, x in attempts.items() if key not in untested]
            ),
            "journeys": sum(
                r["pass"]
                for key, r in controls.items()
                if key not in untested and not key.endswith("-transfer")
            ),
            "transfer": controls.get(k + "-transfer", {}).get("pass"),
            "pilot_nano": spend(subset(pilot)),
            "openai_nano": spend(subset(pilot) | attempts | controls),
            "meta_nano": spend(subset(judge)),
            "gnani_nano": spend(subset(speech)),
            "wer": sample.get("wer"),
        }
    result["spend_nano"] = {
        name: sum(d[name + "_nano"] for d in result["languages"].values())
        for name in ("openai", "meta", "gnani", "pilot")
    }
    for name, cap in (
        ("openai", 120_000_000),
        ("meta", 60_000_000),
        ("gnani", 300_000_000_000),
    ):
        assert result["spend_nano"][name] <= cap
    return result


if __name__ == "__main__":
    import json

    print(json.dumps(build(), indent=2))
