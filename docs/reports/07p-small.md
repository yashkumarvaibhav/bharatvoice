# 07p · Small corrections to public queries

## Progress

Started on task/07p-small at bca4f1e. Replayed the permitted SIMULATED validation recordings in comparison and product modes before editing. Added absolute evidence reads and persisted the age category from the same published rule used at lookup. Relative changes keep their original base. The first 84 focused tests passed.

Added inheritance protection against proposed domestic and INR defaults on short non-domestic revisions. FCNR has no category bands. Tests cover all three products, three languages, successive changes and explicit switches.

Public rupee prices now keep their digits and grouping through the existing privacy checks unless they are exact lakh or crore multiples. The query check separates two distinct principals for totals and comparisons. Unclear repeat assignments use the existing single question. Four short examples are the only planner text changes.

[Intermediate CI 49947355095](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49947355095) exposed two regressions. The third commit also restores invalid-unit retries and preserves explicit product changes in trusted typed fixtures. The local suite passed 1,060 tests before the final fractional-value check. The delivery message records the final tip and its CI gate.

## Offline evidence

[Gate results](../../bench/results-07p/gates.json) cover 2,379 executor checks, 496 omissions, 6,879 boundaries, 8/8 probes, 8/8 reviewer cases, zero rejected out of 147 known-good proposals and all 72 known-bad proposals blocked or corrected. The fixed writer matched 78/78 turns with six necessary questions. Agenda validation covered 265 turns across 144 calls on the separate 07g tapes. The legacy replay accounted for 308/308 turns.

[Validation comparison](../../bench/results-07p/replay.json) used the named 07h validation recordings from correctness_replay.recordings through query_replay.replay on bca4f1e and the final runtime. Both modes replayed 97 calls and 308 turns per build. Two pilot singles had no proposals. All 97 calls per mode passed R7. Each turn retained its kind, wording, citations, rejection list and bank operations. No premature closure or unverified read occurred.

| Mode | Answers, base → tip | Clarifications | Turns with any rejection | Legacy query rejections |
| --- | --- | --- | --- | --- |
| Comparison | 116 → 116 | 104 → 104 | 100 → 100 | 68 → 68 |
| Product | 116 → 116 | 107 → 107 | 99 → 99 | 68 → 68 |

Counts use the final kind and the presence of at least one rejection in turn diagnostics. They can overlap. Replayed proposals are fixed, so they cannot measure changes to the live planner.

## One paid text smoke

[SIMULATED receipts](../../bench/results-07p/luna.json) cover six fresh calls, eight turns and nine gpt-6-luna low requests including one retry. The compact product writer used the local KB, no paid embeddings and no second provider. Seven turns returned cited answers matching the expected figures. The 68-year-old received the senior rate. FCNR and NRO persisted across revisions. The IMPS total for ₹10,000 and ₹10,001 was ₹7.5, and two ₹8,000 transfers cost ₹5.

The Hindi fractional-tenure turn asked for tenure after two invalid responses. The receipts do not establish the raw proposal error. After the smoke, an offline reproduction showed that a fractional numeric proposal with a valid unit could fail the integer check before the readable words were used. The final check reads that evidence first while retaining shape and unit validation. Added three multilingual tests. The one-pass limit means this last adjustment has offline coverage only.

Text turn latency including retrieval and Control was 1,648 ms p50 and 6,861 ms p95 (nearest rank, eight turns, including the retry). The USD 0.06 capped ledger settled USD 0.006836245 for 56,232 prompt and 1,117 completion tokens. This is receipt-based spend without dashboard reconciliation. No speech, AWS, deployment or main merge. D-060 remains open.

## FIX1 progress

Started from 2704d6e. Reproduced the spurious amount question when a comparison included a one-rupee increment. Amount evidence and operand counting now share the same increment reader. Five SIMULATED English, Hindi and Hinglish cases cover a structured increment and an incorrect flat proposal.

A stated age now takes precedence over product adjectives, including when the planner omitted the age. The existing readback speaks the age and the published row identifies the category. An explicit request for a conflicting general-public or non-senior rate retains the existing conflict question. Updated the live conflict fixture to request that rate explicitly and covered its original wording separately as a missing-tenure case.

Short deposit updates labelled new now reference the latest single FCNR, NRE or NRO deposit as revisions. The original resolver already copied the product in simple cases. The change makes the reference explicit and handles an omitted product field when the caller names a different deposit. A switch across FCNR and rupee products starts a fresh offer to avoid silently converting the principal.

[FIX1 paired replay](../../bench/results-07p/fix1/replay.json) used the same permitted 07h recordings on bca4f1e and the revised code. The full comparison and product outputs matched their respective baselines, including all 308 replies and rejection lists per mode. Comparison retained 116 answers, 104 clarifications and 100 turns with a rejection. Product retained 116 answers, 107 clarifications and 99 turns with a rejection. Both retained 68 legacy-query rejections. Two pilot singles still have no proposals.

The [FIX1 gates](../../bench/results-07p/fix1/gates.json) cover the executor, omissions, boundaries, binding, probes, reviewer, fixed writer, agenda and legacy replay. The first increment reader also grouped two short coordinated tenures. A duration-unit exclusion and the original principal check corrected that regression before delivery.

The final local suite passed 1,085 tests, including 22 added FIX1 cases. Ruff passed. The [fresh SIMULATED text smoke](../../bench/results-07p/fix1/luna.json) used nine calls and 12 turns across English, Hindi and Hinglish. All 12 returned cited answers with the expected amounts, rates or product labels. One reference validation failure recovered on retry. All three age answers spoke 68 and the senior category. All three follow-ups retained the product. The saved operation for a proposal labelled new is checked separately by the offline tests.

The 13 Luna low requests including the retry used 80,136 prompt and 1,815 completion tokens. The local ledger and recorded usage both total USD 0.010162940 against the USD 0.02 cap. Text latency including retrieval and Control measured 1,893 ms p50 and 4,219 ms p95 over 12 turns. No dashboard reconciliation or private-set evaluation. The delivery message records the exact tip and CI run.
