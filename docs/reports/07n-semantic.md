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
