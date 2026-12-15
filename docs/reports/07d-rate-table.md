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

## Validation results

The [aggregate receipt](../../bench/results-07d/validation.json) covers all 187 turns at `259bda5`. No question, trace, access code or credential is included. The hard set used 75 OpenAI and 21 Meta writer calls. One later turn received a closure notice after transfer. Singles used 85 Meta writer calls. Neither set was repeated.

| Set | Turns | Table turns | Lookups | One row | Clarify | Cannot confirm | Missing requested value without relevant gap | Empty | Unexpected delivery |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hard | 97 | 80 | 110 | 65 | 6 | 39 | 11/92 | 0 | 0 |
| Singles | 90 | 63 | 97 | 65 | 12 | 20 | 5/62 | 0 | 0 |
| Total | 187 | 143 | 207 | 130 | 18 | 59 | 16/154 | 0 | 0 |

Among the 143 table turns, 82 had only single-row hits, 15 only clarification and 38 only inability. Six combined hits and inability, one combined a hit and clarification, and one combined inability and clarification. Neither set produced stale replies. No answerable single ended in a generic unknown-information template. Nine of 44 two-fact singles were partial. The hard file labels comparisons as single free-form answers, so these are excluded from the two-fact denominator. Explicit inability occurred on 52 public answer turns. It is a safe outcome, not proof of correctness.

The hard one-year domestic FD sequence returned 6.35%, then 7.10% with one extra day, then a comparison including the 7.60% senior rate at age 68, then 7.50% for the senior at 18 months. The short NRE follow-up produced an explicit inability and a team offer without delivery. Coverage still misses the zero-omission goal. Examples included formula-only answers for requested totals, clarification when the balance was identical across branch categories, a residency mismatch, and an explicit end of call after an earlier valid transfer. The automated R2 evidence check passed 49/92 hard parts and 39/62 answerable singles. It tests source identifiers and route, not semantic accuracy.

| Text latency in ms | p50 | p95 | Maximum |
|---|---:|---:|---:|
| All 187 turns | 3,846.71 | 5,917.08 | 9,184.56 |
| 143 table turns | 3,846.71 | 5,917.08 | 8,526.14 |
| Hard table turns | 3,201.46 | 5,565.03 | 7,635.93 |
| Single table turns | 4,360.55 | 6,321.25 | 8,526.14 |

D-074 settled USD 0.606154000 OpenAI and USD 0.037912670 Meta, with no unsettled requests. Including the [D-073 ledger](../../bench/results-07c/d073/validation.json), OpenAI settled USD 1.170792800 and held USD 0.158260000, at most USD 1.329052800 of 1.50. Meta settled USD 0.103215444 and held USD 0.099514660, at most USD 0.202730104 of 0.30. Reservations count as maximum possible spend, not confirmed charges.

## Offline follow-up

The final publication has 460 rows in eight families, five conflict groups and zero unmapped numeric value passages on the 198-passage rate sheet. The replay exposed a general cash withdrawal row being used for a daily debit-card limit. The compiler now separates account transaction limits from daily card limits by channel and period. It also includes the conflicting monthly credits in the DOCX. Selection now normalizes additional vehicle, occurrence, currency and account labels. The renderer handles duplicate statements, singular percentage-point differences and short English list fragments. Fake cases and source mutations cover these changes. The measured results above have not been recomputed or extrapolated to this revision.

Final local verification used `DATABASE_URL=postgresql:///postgres make test`. Ruff passed and pytest reported 539 passed with the local pgvector test skipped. A second offline compilation produced byte-identical JSON, CSV and coverage Markdown. No second paid validation pass.
