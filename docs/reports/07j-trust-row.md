# 07j · SIMULATED tariff applicability

## Progress

Branched from e68c462 and captured 308 parent turn views from the permitted validation recordings in a private temporary directory. The first pass separates caller number roles, resolves changes to withdrawal rights and direction and tracks the source turn and certainty of conditions. No provider requests.

The first CI run after the parser change exposed a missing diagnostic for an obsolete variant. The binder now records that decision, separates independent resolutions from accepted proposals and asks about uncertain tariff dimensions. The 7.60% senior assertion is unchanged. Its diagnostic now reads `resolved`. The combined applicability, operation, binding, switch, answer flow, boundary-table and agenda subset passed 298 tests. A replay during development caught a lost third comparison member, fixed by respecting the requested cardinality.

A collapsed unsupported proposal now goes back to caller spans before Control schedules the work. The local routing subset passed 187 tests, followed by 11 new mixed-opening, team-choice and compact follow-up tests. Replay still has only two changed replies, both comparisons. No paid calls.

Extended the tests to punctuated increments, fee and principal within one clause, repeated uncertainty, both loan products in a comparison, and recovery of public prose after a mixed gap. The public-only recovery shares the existing deadline and cannot supply a read or action. A missing amount for a restricted non-callable offer now prompts for clarification. The first offline pilot matched four openings and citation sets.

## Policy and limits

The caller establishes applicability. [Operations](../../dialogue/operations.py) preserve the public turn index that established each condition, any explicit retention or relative base and categorical confidence. Confidence describes evidence, not a calibrated probability. A product change or fresh request drops the obsolete frame. Specific references can select a comparison member. The compact writer gets confirmed values only. A quoted fee, rate, count or age cannot itself change a principal. The public diagnostics include number roles without the caller's text.

The [binder](../../dialogue/bound.py) checks a proposed cell against the confirmed scope for its member. If the proposal conflicts, the published candidates determine the result. An uncertain material condition instead gets one distinguishing question. Relative terms are resolved before testing exclusion. An increment without a base stays unresolved. Minimum-deposit checks and a complete tariff search precede a negative availability answer. Calendar comparison uses 365 days per full year and 30 days per residual month, as in 07i.

The [flow tests](../../tests/test_gap_routing.py) use the SIMULATED controller. After a collapsed plan, the caller's spans separate a visible unique public tariff, a read and unsupported work. For a prose question a compact public-only replan can use the existing evidence. The ordinary verification and confirmation boundaries remain in force. Only remaining topics reach the queue. Several specialists prompt for a choice before any receipt.

### Deviations and compatibility

- Kept the documented standard domestic FD offer for generic requests and the full spoken applicability labels. Restricted non-callable offers need an amount. No default proves exclusion. When every location publishes identical terms, 07i still speaks both independently labelled rows. This avoids silently choosing a location. The test for that behavior is unchanged.
- Kept the historical correction flag and outcome for existing harness consumers. The new per-row decisions distinguish accepted, independently resolved and omitted-member completions. The diagnostic assertion in [test_binding_switches](../../tests/test_binding_switches.py) changed from `corrected` to `resolved`. The required 7.60% senior rate and the no-figure clarification checks are intact.
- Kept operations, alternatives, arithmetic operands, source precedence, the agenda, Luna low compact and Ember compact fallback. The only additional retry case is a collapsed mixed plan that needs a separate public verdict. It shares the single recovery budget and original deadline. It cannot authorize personal work. An explicit human request or mandatory safety route still takes priority.
- Language recognition has a finite vocabulary. Conditions outside it can remain ambiguous. The investment publication has only one cell. Its negative control is a cross-product proposal, rather than a fabricated second published price. No historical fixture was relabelled.

## Offline validation

The [paired replay](../../bench/results-07j/replay.json) uses the same recorded proposals on e68c462 and the code below. Only the specified 07h validation recordings and summary files were used. Two pilot singles lacked proposals. Calls repeat across writer and knowledge settings. No external grader, test set or sealed call was used.

| D-060 check | Observed result |
|---|---|
| R1 | 234/234 delivered financial rows match the parsed dimensions and appear in speech. 41/41 scoped comparison members and 34/34 computed conclusions appear. |
| R2 | 92/92 sourced turns with recorded retrieval lists have their citations present. 232 of 333 requested part snapshots on planner turns were answered. This includes pending and unsupported work in the denominator. |
| R3 and R4 | 27 transfers, all acknowledged. 308/308 turn kinds and teams match the parent. These counts cannot establish semantic recall or correct destination independently. |
| R5 | 25 verification requests, 5 confirmation requests, no premature personal disclosure or write. Bank operations match on every turn. |
| R6 | All 308 snapshots accounted for, 235 entirely answered or transferred. The 49 failed part snapshots include five cancellations. There are no unplanned parts. |
| R7 | 97/97 call runs meet the structural check, zero premature closures. |

306/308 replies and 307/308 citation sets match the parent. Both differences are for a comparison with the preceding card. In one whole-publication replay the same prices are now in caller order. In one compact replay the omitted partner and the ₹500 difference with applicable taxes are now included. No source-bearing turn or verified read disappeared.

### Every model disagreement

The denominator is 228 checked model row proposals, counted before speech deduplication. 222 were accepted and 6 disagreed across 4 of 308 turns. Locally completed comparison members and passage-only proposals are separate. The [receipt](../../bench/results-07j/replay.json) includes the exact delivered sentences. These are published tariff renderings only.

| Validation cell | Proposal → resolution | Spoken result |
|---|---|---|
| hard / Luna low whole | rates-2-0-12:2 → rates-2-0-11:2 | Senior domestic callable FD, 15 months 1 day to 18 months, below 3 crore, 7.50% per annum |
| hard / Luna default whole | rates-2-0-10:1 → rates-2-0-10:2 | Senior domestic callable FD, 12 months 1 day to 15 months, below 3 crore, 7.60% per annum |
| hard / Ember whole | rates-1-2-5 cells 1 and 2 → cells 4 and 5 for each, cell 3 → cell 6 | NRO current account minimum balance ₹5,000 each for urban and core. Interest rate NA. Identical sentences merged. |
| pilot / Luna default whole | rates-2-0-12:2 → rates-2-0-11:2 | Repeat of the 18-month senior domestic callable FD result at 7.50% per annum, below 3 crore |

These mechanical checks cannot certify D-060 or rule out a misinterpreted caller condition. The inherited renderer repeats “Current current” in the NRO wording. Its tariff values and labels agree with the publication.

### Reproduction

Use Python 3.12, the frozen environment, Node, an isolated local PostgreSQL 16 with pgvector for `DATABASE_URL` and an approved indexed public corpus for `BV_KB_DSN`. Capture parent views privately on e68c462 by iterating `correctness_replay.replay()` and writing JSONL pairs of `[folder, name, new["id"], zero_based_turn]` and each new turn. Keep these outside the checkout. Omit the baseline flag to run without the parent comparison.

```sh
export CI=true
make test
npm test
uv run --frozen python -m scripts.integration
uv run --frozen python -m scripts.live_check
.venv/bin/python -B ../logs/eval-checks/07h-synthetic-probes.py
.venv/bin/python -B ../logs/eval-checks/reviewer-false-acceptance.py
.venv/bin/python -c 'from scripts.benchmark.binding_suite import fixtures, measure; print(measure(fixtures()))'
uv run --frozen python -m scripts.benchmark.rate_edges
uv run --frozen python -m scripts.benchmark.correctness_replay --baseline "$PRIVATE_BASELINE"
uv run --frozen python -m scripts.benchmark.correctness_smoke
```

## Final gates and cost basis

The [offline gate](../../bench/results-07j/gates.json) includes 922 Python tests, 7 browser tests, 11 SIMULATED integration scenarios, the fake-provider socket rehearsal, 8/8 synthetic probes, 8/8 reviewer checks and 4/4 matching dry-run openings and source sets. Ruff passed. The [paired fixtures](../../bench/results-07j/binding.json) gave zero false rejections in 147 and caught all 72 corruptions. The [6,879 boundary checks](../../bench/results-07j/edges.json) include 1,935 incompatible proposals.

The [cost harness](../../scripts/benchmark/compare_writers.py) now assumes that observed fallback, retry, recovery writer and recovery embedding use per active writer turn repeats. It divides total charges by active writer turns, so a second attempt adds cost without inflating the denominator. It reports Ember fallback separately from an Ember primary. Unreceipted reservations remain in the upper estimate. Removed the hypothetical Sol review charge. All other pricing inputs, pulse rounding, 2.5 requests per minute, ₹92.33/USD and contingency remain unchanged. A comparison with fallback disabled or a pilot with recovery unused contributes zero for that path. Production incidence remains unknown.

[CI 49778987701](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49778987701) passed on 0029ba1, including the Docker rehearsal, before the first paid request. The one-use [pilot](../../scripts/benchmark/correctness_smoke.py) used only the four public validation turns from the permitted d0b0b66 pilot and the approved local index. The [receipts](../../bench/results-07j/smoke.json) show four GPT-6 Luna low answers, all four checked openings identical to the final text and all four citation sets matching validation. No failed attempts, retries, Ember calls, recovery requests, query embeddings, live speech, AWS resources or deployment. Meta fallback and recovery are covered by mocks.

The four receipts and private ledger reconcile to USD 0.00314520, leaving USD 0.09685480 of the 07j cap. Input 22,736 tokens, output 607, cached reads 0 and writes 22,724. No dashboard reconciliation. The harness projects ₹1.64 per connected minute for this sample. Four text turns cannot establish live voice costs, production latency or fallback frequency.

The line below identifies the tested runtime commit. The delivery commit adds evidence and documentation only. Its exact SHA and CI run are reported separately.

07j DONE 0029ba155a6a97ebea0eab61b87f38843ab2bc3e CI 49778987701
