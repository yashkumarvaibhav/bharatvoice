# 07l · Clarify only material differences

## Progress

Started from e0d7290 on the existing task/07k-structured-query branch. Preserved the 308 permitted validation views privately before changing the runtime. The [original executor suite](../../bench/results-07l/edges.json) passed 2,379 checks. The [new omission suite](../../bench/results-07l/material.json) passed 496 checks across the four published products. The first focused set passed 45 tests. No provider calls at this stage.

The 60 synthetic calls and their structured queries stay fixed. Two 07k labels required questions that D-089 now expressly rules out. Call 9 turn 1 now expects the one applicable callable rate of 7.10% without an amount. Call 18 now expects the regular 7.00% offer with the senior alternative. The previous results remain in [07k](07k-structured-query.md).

The [fixed writer replay](../../bench/results-07l/fixed.json) passed all 78 turns with six required questions. The compact provider now checks nested query validity on a private copy of the public state before accepting a response. The 24 live adapter tests passed, including empty output, invalid query fallback, shared timeout, conflicting conditions and the no-price fallback after two invalid responses.

CI 49794898379 caught two outage-copy regressions. The exhausted-provider message now acknowledges the outage and asks one next-step question in the caller's language. Both previously failing tests passed locally, including the mixed verified read.
