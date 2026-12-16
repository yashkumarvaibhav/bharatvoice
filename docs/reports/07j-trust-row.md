# 07j · SIMULATED tariff applicability

## Progress

Branched from e68c462 and captured 308 parent turn views from the permitted validation recordings in a private temporary directory. The first pass separates caller number roles, resolves changes to withdrawal rights and direction and tracks the source turn and certainty of conditions. No provider requests.

The first CI run after the parser change exposed a missing diagnostic for an obsolete variant. The binder now records that decision, separates independent resolutions from accepted proposals and asks about uncertain tariff dimensions. The 7.60% senior assertion is unchanged. Its diagnostic now reads `resolved`. The combined applicability, operation, binding, switch, answer flow, boundary-table and agenda subset passed 298 tests. A replay during development caught a lost third comparison member, fixed by respecting the requested cardinality.

A collapsed unsupported proposal now goes back to caller spans before Control schedules the work. The local routing subset passed 187 tests, followed by 11 new mixed-opening, team-choice and compact follow-up tests. Replay still has only two changed replies, both comparisons. No paid calls.

Extended the tests to punctuated increments, fee and principal within one clause, repeated uncertainty, both loan products in a comparison, and recovery of public prose after a mixed gap. The public-only recovery shares the existing deadline and cannot supply a read or action. A missing amount for a restricted non-callable offer now prompts for clarification. The first offline pilot matched four openings and citation sets.
