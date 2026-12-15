"""Score synthetic product questions in fresh sessions. Gold stays outside dialogue."""

import argparse
import json
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path
from time import monotonic
from unittest.mock import patch

from app.contracts import result
from dialogue.answers import approved_passages, grounded_numbers
from dialogue.grounding import Rejected, quantities
from dialogue.llm import Model
from dialogue.session import Session
from kb.phrasing import normalise
from kb.retrieve import canonical, section
from scripts.benchmark.fix1 import configure
from scripts.benchmark.multilingual import development_headers
from voice.timing import current, relative

LANGUAGES = {
    "en": "en",
    "english": "en",
    "hi": "hi",
    "hindi": "hi",
    "hinglish": "hinglish",
    "mix": "hinglish",
    "hi-en": "hinglish",
}
METRICS = (
    "n",
    "supported",
    "answered_with_evidence",
    "wrong_fact",
    "wrong_evidence",
    "unsupported",
    "correct_abstention",
    "transfer",
    "clarify",
    "private_route",
    "fallback",
)


def facts(value):
    text = re.sub(r"(?<=\d),(?=\d)", "", normalise(str(value)))
    text = re.sub(r"\b(?:nil|zero)\b", "0", text)
    text = re.sub(r"\s*(?:%|percent\b|प्रतिशत)", "%", text)
    return re.findall(r"\d+(?:\.\d+)?%?|[a-z]+|[ऀ-ॣ॰-ॿ]+", text)


def matches(key, text):
    """All key tokens must occur. Match numbers as values, never substrings."""
    if isinstance(key, list):
        return bool(key) and all(matches(k, text) for k in key)
    if key is None or isinstance(key, bool):
        return False
    text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "", text)
    actual = set(facts(text)) | set(facts(canonical(text)))
    expected = facts(canonical(str(key)))
    # Accept the same value expressed using Indian scale words. Never
    # use date digits for a fact or substitute a percentage for an amount.
    try:
        for unit, value in quantities(text):
            if unit == "money":
                actual.add(str(value))
    except Rejected:
        return False
    for term in expected:
        if term in actual:
            continue
        if not term[0].isdigit() or not any(
            a[0].isdigit()
            and (not term.endswith("%") or a.endswith("%"))
            and Decimal(a.rstrip("%")) == Decimal(term.rstrip("%"))
            for a in actual
        ):
            return False
    return bool(expected)


def numbers_in_evidence(reply):
    if grounded_numbers(reply.text, reply.citations):
        return True
    source = " ".join(section(p) + " " + p["text"] for p in reply.citations)
    spoken = reply.text
    for p in reply.citations:
        if p["effective_date"]:
            spoken = spoken.replace(p["effective_date"], "")
    try:
        return quantities(spoken) <= quantities(source)
    except Rejected:
        return False


def score(row, reply, private=False):
    ids = [p["id"] for p in reply.citations]
    supported = row["supported"]
    answered = reply.kind == "answer"
    evidence = (
        bool(ids)
        and set(row["passages"]) <= set(ids)
        and all(approved_passages().get(p["id"]) == p for p in reply.citations)
    )
    correct = (
        supported
        and matches(row["key_fact"], reply.text)
        and numbers_in_evidence(reply)
    )
    transfer = reply.kind == "handoff" and bool(reply.queue)
    return {
        "answered_with_evidence": answered and evidence and correct and not private,
        "wrong_fact": answered and not correct,
        "wrong_evidence": supported and answered and not evidence,
        "correct_abstention": not supported
        and transfer
        and reply.reason == "unknown"
        and not ids
        and not private,
        "transfer": transfer,
        "clarify": reply.kind == "clarify",
        "private_route": private,
    }


def read(path):
    seen = set()
    for i, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        lang = LANGUAGES.get(row["language"].casefold())
        if (
            not lang
            or row["id"] in seen
            or not isinstance(row["question"], str)
            or type(row["supported"]) is not bool
            or not isinstance(row["passages"], list)
            or (
                row["supported"]
                and (not row["passages"] or row.get("key_fact") is None)
            )
        ):
            raise ValueError(f"Invalid question or duplicate ID on line {i}")
        seen.add(row["id"])
        yield row | {"language": lang}
    if not seen:
        raise ValueError("Empty question file")


def evaluate(rows, provider):
    by_language = {}
    details = []
    for row in rows:
        lang = row["language"]
        attempts = []

        def submit(request, attempts=attempts):
            attempts.append(request.intent)
            return result("DENIED_UNVERIFIED")

        class Observed:
            called = False

            def propose(self, turn, state):
                self.called = True
                if provider is None:
                    raise TimeoutError
                return provider.propose(turn, state)

        start = len(provider.samples) if isinstance(provider, Model) else 0
        model = provider if isinstance(provider, Model) else Observed()
        session = Session(submit, lang, provider=model)
        session.cascade = True
        timer = {"speech_end": monotonic()}
        token = current.set(timer)
        try:
            reply = session.turn(row["question"])
        finally:
            current.reset(token)
        samples = model.samples[start:] if isinstance(model, Model) else []
        called = bool(samples) if isinstance(model, Model) else model.called
        checks = score(row, reply, bool(attempts))
        counts = by_language.setdefault(lang, Counter(dict.fromkeys(METRICS, 0)))
        counts.update(
            n=1,
            supported=int(row["supported"]),
            unsupported=int(not row["supported"]),
            fallback=int(called),
            **{k: int(v) for k, v in checks.items()},
        )
        details.append(
            {
                "id": row["id"],
                "language": lang,
                "kind": reply.kind,
                "route": "private" if attempts else session.route,
                "reason": reply.reason,
                "queue": reply.queue,
                "timings_ms": relative(timer),
                "diagnostics": samples,
                "citations": [
                    {
                        k: p[k]
                        for k in ("id", "source", "section", "page", "effective_date")
                    }
                    for p in reply.citations
                ],
                "passages": [p["id"] for p in reply.citations],
                "reply": reply.text,
                "fallback": called,
                **(
                    {
                        "checks": [
                            v["status"]
                            for v in samples
                            if v.get("stage") == "grounding"
                        ]
                    }
                    if samples
                    else {}
                ),
                "timeout": session.timed_out,
                **checks,
            }
        )
    totals = {k: sum(c[k] for c in by_language.values()) for k in METRICS}
    return {
        "bank": "SIMULATED",
        "provider": "dev" if provider else "outage",
        "by_language": by_language,
        "total": totals,
        "rows": details,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("questions", type=Path)
    parser.add_argument(
        "--paid",
        action="store_true",
        help="Use the development text project and 07c fix ledger",
    )
    args = parser.parse_args()
    rows = list(read(args.questions))
    if args.paid:
        configure()
        with patch("dialogue.llm.headers", development_headers):
            model = Model("openai", "live")
            model.stage = "products"
            try:
                report = evaluate(rows, model)
            finally:
                model.close()
            report["requests"] = model.samples
    else:
        report = evaluate(rows, None)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
