# 07d · SIMULATED tariff lookup

## Progress

- Started from D-073 on `task/07c-answers`. The [compiler](../../scripts/compile_rate_table.py) uses deterministic parsing and source-specific header and exception mappings. No paid extraction, AWS resources or UI changes. See the [review CSV](../../data/kb/rate_table.csv), [compiled JSON](../../data/kb/rate_table.json) and [passage inventory](../../bench/results-07d/coverage.md).
- The one-call public planner proposes `table_lookup` slots, including a case per comparison operand. [Selection](../../kb/rate_table.py) uses normalized conditions and a pinned publication. [Rendering](../../dialogue/tariffs.py) uses only selected rows, localized templates and checked arithmetic. The free-text checker rejects generated tariff claims, including in stream previews. The catalogue omits tariff values. Existing protected requests stay with Control.
- [Offline tests](../../tests/test_rate_table.py) include 75 multilingual normalization examples, 365 vs 366 days, rupee and USD slab boundaries, generated-file equality, evidence mutation, conflicts and arithmetic. [Fake conversations](../../tests/test_answer_flow.py) cover an age correction, NRE, same-period senior follow-ups, mixed comparisons and suppression of injected prices.
- The paid pass used `259bda5` with 455 rows and four conflict groups. Its local suite passed 533 tests with one pgvector skip and [CI passed](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49665896088). The later offline changes below have no new paid score.

## Measurement

Text only, once per specified validation case. Two isolated workers ran the rubric harness on the hard conversations and singles. Each worker processed its file serially with a shared SQLite budget ledger and distinct call state per case. The hard worker started on OpenAI and moved to Meta when the remaining balance could no longer safely cover another cold request. The singles worker used Meta. Both used low reasoning. Cost limits included all earlier D-073 reservations. The replay allowed 25 seconds to collect streaming usage receipts. The deployed code still has an eight-second deadline. Latency is nearest-rank wall time around the SIMULATED text turn, including routing, inference and checks. It excludes audio and does not estimate deployed voice latency.

The harness counts a table turn once when any lookup attempt is recorded. A comparison can produce multiple lookups and a turn can have different outcomes for different parts. Counts of one row, clarification and inability describe individual lookup attempts unless explicitly marked as turn counts. A row hit alone does not establish that the planner requested the right product or condition. See the [flow review definitions](07c-answers.md#d-073-validation-at-57d09fd). A clarifying question satisfies the dialogue protocol for genuine ambiguity but still counts as a missing value on an answerable turn when no relevant gap was spoken. No sealed inputs or model-based grading.

## Limits

The [architecture](../ARCHITECTURE.md) explains source binding, readback and demo day normalization. A literal cell and normalized slot match do not prove interpretation of a merged heading. The CSV is ready for review. No owner or bank approval is implied. Mixed Hindi and Hinglish replies can retain English product names and cell wording. Limits without published calculation rules, unmatched conditions and ambiguous exceptions can require a team. Free text remains subject to the limits of quote checks.
