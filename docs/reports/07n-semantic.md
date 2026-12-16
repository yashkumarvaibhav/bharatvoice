# 07n · Evidence and semantic validation

## Progress

Started on task/07n-semantic at bca4f1e. All bank operations and calls are SIMULATED.
The [offline receipts](../../bench/results-07n/) distinguish the frozen 60-call writer oracle from the two historical validation replays. The latter predate structured queries. They test agenda safety and compatibility, not new generation quality. Each replay validates every agenda, checks for premature closure, pre-verification reads and card writes, and checks structural R7.

| Stage | Change | Offline gate | Paid measurement |
|---|---|---|---|
| [1](../../bench/results-07n/1.json) | Complete numerical spans, age recovery and signed offsets. Caller percentages cannot price an offer. Executor fixtures now supply literal numerical evidence. | 40 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [2](../../bench/results-07n/2.json) | Lossless public ₹ spans, ordered AMOUNT references, proposed fees, changes, comparisons and repeats. Literal compatibility inputs also require full coverage. No public_currencies port. | 51 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [3](../../bench/results-07n/3.json) | Independently check stated categories against the published age threshold. Require one clarification on conflict. | 60 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [4](../../bench/results-07n/4.json) | Separate stated, inherited, inferred, uncertain and offered conditions. Recompute offers after confirmed fields. Preserve non-domestic terms and read back conditions. | 70 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [5](../../bench/results-07n/5.json) | Request nonce and KB-scoped F and P handles. Reject incompatible cells. Restore exact whole lakh/crore formatting. | 73 counterexamples, 78/78 fixed, 97/97 each mode | Checkpoint |

## Stage checks

Stages 1–4 each produced 116 answer turns in both historical modes. Stage 5 produced 113. Four old whole-KB proposals no longer passed the compact directory check in each mode. Three prior answers became questions. The fourth was already a question. This is a cost of enforcing current-request scope. Product fallback attempts increased from 31 to 35. Both modes still refused 68 retired price proposals. Preset retries now have a separate retry reason, since a same-provider retry is not a fallback.

CI caught two regressions on stages 2–4 outside the focused gates. Preserving every grouped amount verbatim broke the legacy whole-lakh representation and a rules-only FD exclusion at three crore. Stage 5 uses exact integral lakh or crore forms only for their multiples. Other approved grouped prices remain intact. Both failing tests passed again. The structured planner also accepts old literal pairs with full occurrence validation, and exact old evidence IDs only when present in the current directory with the right type. Retired price claims can only produce a clarification.
