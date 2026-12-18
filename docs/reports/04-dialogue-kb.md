# 04 Offline dialogue and knowledge base

## Progress

- Read steps 01–03 and the SIMULATED Control contract at 96f8e37. Froze the [evaluation queries and relevance sets](../../scripts/evaluate_kb.py) and captured the original top five before changing search.
- Baseline CI 49259752592 passed. Ranker push 8fc31e0 failed CI 49259970832 on Ruff C405. Replaced the list-to-set conversion. Added eight post-freeze queries and reviewed multilingual answer templates.
- CI 49260229404 passed at 89b5f94. Added serial text dialogue and typed adapter tests. The first PostgreSQL J2 replay exposed a numeric type mismatch. After accepting whole-rupee decimal results, local PostgreSQL 16 passed 70 tests including J2 and J3.
- CI [49260920781](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49260920781) passed at 8d0cb01. Added FD term and residency carryover, verified variant follow-ups, ambiguity and timeout tests. Local PostgreSQL 16 passed 75 tests and Ruff. Ran the README example through a Hindi switch. The completion message identifies the final push and run.

## Retrieval results

[Raw before/after candidates](04-retrieval.json) · [Evaluator and relevance sets](../../scripts/evaluate_kb.py) · [Case rationale](../TEST-CASES.md)

A hit means at least one relevant passage in the first one or five candidates. A correct abstention means an empty result on a query without an approved comparison or product-specific answer. Each language counts separately. The search function receives the query string alone. The evaluator owns the IDs, relevance sets and grouping. No fixture labels, expected intent or test IDs enter dialogue or ranking.

| Set | Answerable | Before @1 | After @1 | Before @5 | After @5 | Correct abstentions before → after |
|---|---:|---:|---:|---:|---:|---:|
| TC8 English and Hindi | 12 | 4 | 12 | 6 | 12 | 0/4 → 4/4 |
| TC1.05 and .08 | 4 | 0 | 4 | 2 | 4 | — |
| TC2.08–.10 | 6 | 1 | 6 | 2 | 6 | — |
| Synthetic development paraphrases | 11 | 1 | 11 | 4 | 11 | 0/1 → 1/1 |
| Synthetic post-freeze paraphrases | 7 | 1 | 6 | 2 | 6 | 0/1 → 0/1 |
| Total | 40 | 7 | 39 | 16 | 39 | 0/6 → 5/6 |

The first 38 questions were available during development. The eight blind queries were written after freezing rank behavior at 8fc31e0. Both versions were scored on them. The synthetic NRE 24-month reference was corrected for both runs from rates-3-0-7 to rates-3-0-6 after checking the inclusive upper endpoint on page 3. The NRE table starts at 12 months. The former offset skipped three rows.

Two retrieval failures remain. Blind-2 asks to pledge an FD for cash. The ranker returns term and minimum passages instead of the overdraft. Blind-7 asks about rewards for internet purchases. Generic card hits are irrelevant. The answer layer offers Deposits and Cards respectively with no claim. Those fallbacks were tested after observing the misses. Blind-5 retrieves an eligible candidate but the answer template still defers the unspecified variant. TC1 retrieval measures candidate availability only. The dialogue needs a verified account variant before discussing personal terms. TC8.02 counts the zero-balance alternative as relevant, with no salary-to-product rule. A hit alone cannot validate all conditions or an end-to-end conversation.

Run from the root with `uv run --frozen python -m scripts.evaluate_kb`. It compares current ranks to the recorded candidates and prints both summaries and current misses. To regenerate baseline candidates without a checkout change, run the following from the branch with local history.

```sh
d=$(mktemp -d)
git show 96f8e37:kb/search.py > "$d/original.py"
PYTHONPATH="$d:." uv run --frozen python - <<'PY'
import json, original
from scripts.evaluate_kb import ROOT, REPORT, cases
original.__file__ = str(ROOT / "kb/search.py")  # resolve the same corpus
before = {k: [p["id"] for p in original.search(q)] for k, q, _ in cases()}
assert before == json.loads(REPORT.read_text())["before"]
PY
```

## Dialogue and trust boundary

All integrations are SIMULATED. [Session](../../dialogue/session.py) uses fixed local rules even with no model or STT. Language is explicit. Only typed proposals leave the session. The trusted adapter attaches identity and proof, serializes calls, owns the confirmed request ID and must suppress stale callbacks. See [usage](https://github.com/yashkumarvaibhav/bharatvoice/blob/094243f95013ae2ffda81632e108d696b5669626/README.md#offline-dialogue--simulated) and [Control](../CONTROL-LAYER.md). The PostgreSQL tests exercise real Control decisions with a synthetic caller. They verify ordered account selection across a switch and one temporary debit block after an independent keypad event. A correction, cancellation, spoken yes or secret during readback voids the request. Missing, stale, contradictory and pending outcomes cannot authorize success. Transfer text is an offer only.

[Tests](../../tests/test_dialogue.py) include both languages of the public cases, appendix A–G and Hinglish H, partial reads, unsupported profile comparisons and unavailable sources. Unrecognized intent gets one clarification and then a named offer. Missing card kind and duration are separate slots. The rule set has no calibrated statistical confidence or general free-form intent coverage. This step does not implement all 139 personal annotations, queue acknowledgement, speech recognition or synthesis. The adapter must discard the session at call end. Input filtering drops labelled secrets and suspicious digit runs before routing, retains no transcript and has no logging or model sink. Unlabelled secrets resembling a legitimate suffix, arbitrary paraphrases and noisy speech remain limitations. Never use real customer input.

## Grounding limits

[Templates](../../dialogue/answers.py) require the reviewed corpus digest and matching passages. Each citation carries file, section, page, date, passage ID and source text. DOCX page and date are null because the source supplies neither. Rates come from the 2026-04-23 PDF. Domestic callable examples below ₹3 crore show regular and senior columns separately. NRE and NRO use their own rows. Only whole-month slabs are selected. A missing profile permits a conditional example only. No maximum from the conflicting CASA summary, individual eligibility, cheapest-card claim, penalty amount or document checklist is inferred. The sources lack a complete accrual, compounding and payout calculation basis, so even with principal and tenure the system declines rupee estimates and offers Deposits. No external service, UI change or new dependency.
