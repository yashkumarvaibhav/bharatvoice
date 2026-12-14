"""Offline, deterministic speech scoring. No model, database, network or audio required."""

import json
import math
import re
import unicodedata
from pathlib import Path

ROOT = Path("bench/results")
FIXTURES = Path("tests/fixtures/test_cases.jsonl")
DIGITS = {
    w: str(i)
    for words in [
        "zero one two three four five six seven eight nine",
        "शून्य एक दो तीन चार पाँच छह सात आठ नौ",
    ]
    for i, w in enumerate(words.split())
}


def normalise(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in text)
    words = [DIGITS.get(w, w) for w in text.split()]
    return re.sub(
        r"(?<!\d)(?:\b\d ){1,}\d\b", lambda m: m[0].replace(" ", ""), " ".join(words)
    ).split()


def distance(left, right):
    # Myers bit-vector edit distance, using arbitrary precision bitmasks.
    if not left:
        return len(right)
    masks = {}
    for i, word in enumerate(left):
        masks[word] = masks.get(word, 0) | (1 << i)
    pos, neg, score = -1, 0, len(left)
    top = 1 << (score - 1)
    for word in right:
        x = masks.get(word, 0) | neg
        diff = (((x & pos) + pos) ^ pos) | x
        up = neg | ~(diff | pos)
        down = pos & diff
        score += bool(up & top) - bool(down & top)
        up = up << 1 | 1
        pos = down << 1 | ~(diff | up)
        neg = up & diff
    return score


def stats(values):
    data = sorted(v for v in values if v is not None)
    return {
        "n": len(data),
        "p50": data[math.ceil(len(data) * 0.5) - 1] if data else None,
        "p95": data[math.ceil(len(data) * 0.95) - 1] if data else None,
    }


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def compare(ref, hyp):
    a, b = normalise(ref["text"]), normalise(hyp["hypothesis"])
    c, d = "".join(a), "".join(b)
    return {
        "words": len(a),
        "word_errors": distance(a, b),
        "chars": len(c),
        "char_errors": distance(c, d),
        "correct": int(ref["language"] == hyp["detected"]),
    }


def summary(rows, engine):
    totals = {
        key: sum(r[key] for r in rows)
        for key in (
            "words",
            "chars",
            "word_errors",
            "char_errors",
            "correct",
            "seconds",
        )
    }
    cost = (
        sum(max(15, math.ceil(r["seconds"])) * 0.0004 for r in rows)
        if engine == "aws"
        else 0
    )
    return {
        **totals,
        "n": len(rows),
        "wer": round(totals["word_errors"] / totals["words"], 5),
        "cer": round(totals["char_errors"] / totals["chars"], 5),
        "lid": round(totals["correct"] / len(rows), 5),
        "asr_usd_per_min": round(60 * cost / totals["seconds"], 6),
        **{
            k: stats([r.get(k) for r in rows])
            for k in ("partial_ms", "final_ms", "tts_ms", "stop_ms")
        },
    }


def aggregate(refs, hypotheses, engine, tts=None):
    refs = {r["id"]: r for r in refs}
    assert len({r["id"] for r in hypotheses}) == len(hypotheses)
    groups = {}
    for hyp in hypotheses:
        ref = refs[hyp["id"]]
        row = {**hyp, **compare(ref, hyp), "tts_ms": (tts or {}).get(hyp["id"])}
        for name in {
            "all",
            ref["language"],
            ref["group"],
            ref["group"] + "/" + ref["language"],
        }:
            groups.setdefault(name, []).append(row)
    return {key: summary(rows, engine) for key, rows in sorted(groups.items())}


def score():
    refs = lines(FIXTURES)
    tts = {key: round(t * 1000, 2) for key, t, _ in lines(ROOT / "tts.jsonl")}
    assert set(tts) == {r["id"] for r in refs}
    aws = lines(ROOT / "aws.jsonl")
    sample = {r["id"] for r in aws}
    result = {
        "optimistic": {},
        "matched": {},
        "unverified": {},
        "owner": "deferred to 02c",
    }
    for engine in ("aws", "local", "gpu"):
        path = ROOT / (engine + ".jsonl")
        if path.exists():
            data = lines(path)
            if engine != "aws":
                assert {r["id"] for r in data} == set(tts)
            result["optimistic"][engine] = aggregate(refs, data, engine, tts)
            result["matched"][engine] = aggregate(
                refs, [h for h in data if h["id"] in sample], engine, tts
            )
        rec = ROOT / ("rec-" + engine + ".jsonl")
        if rec.exists():
            result["unverified"][engine] = aggregate(
                lines(Path("bench/unverified.jsonl")), lines(rec), engine
            )
    events = json.loads(Path("docs/reports/02b-barge.json").read_text())
    result["browser_stop_ms"] = {
        lang: stats(
            [round(e["stopMs"], 2) for e in events if lang in (e["lang"], "all")]
        )
        for lang in ("en", "hi", "mix", "all")
    }
    (ROOT / "summary.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )
    comparison(result)
    return result


def comparison(result):
    output = [
        "# Speech comparison · SIMULATED banking",
        "",
        "Cells give file count, WER %, CER % and language accuracy %, in that order. A dash means no observation. Compare engines on the same files in the matched table. All synthetic speech is optimistic.",
        "",
        "See [summary](summary.json) for edit counts, denominators, p50/p95 timing samples and cost per minute. See [run notes](../../docs/reports/02b-live-speech.md) for masking and scoring rules.",
    ]
    for key, title in (
        ("matched", "Matched Kajal sample"),
        ("optimistic", "All available Kajal files by engine"),
        ("unverified", "Organiser recordings · unverified references"),
    ):
        output.extend(
            [
                "",
                "## " + title,
                "",
                "| Group or language | Transcribe | CPU small | GPU large-v3 |",
                "|---|---|---|---|",
            ]
        )
        groups = result[key]
        names = set().union(*(set(rows) for rows in groups.values()))
        for name in sorted(
            names, key=lambda n: (n != "all", n[0].isupper(), "/" in n, n)
        ):
            cells = [name]
            for engine in ("aws", "local", "gpu"):
                row = groups.get(engine, {}).get(name)
                cells.append(
                    "—"
                    if not row
                    else str(row["n"])
                    + " · "
                    + " · ".join(f"{100 * row[k]:.1f}" for k in ("wer", "cer", "lid"))
                )
            output.append("| " + " | ".join(cells) + " |")
    (ROOT / "comparison.md").write_text("\n".join(output) + "\n")


if __name__ == "__main__":
    score()
