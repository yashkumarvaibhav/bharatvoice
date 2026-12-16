# 07k · Structured public queries

## Progress

Started on fc4e16e. Captured 308 parent turn views privately from the permitted validation recordings. The [offline executor](../../dialogue/query_executor.py) passed [1,923 generated checks](../../bench/results-07k/edges.json) over 117 distinct rows in the pinned SIMULATED publication. No provider requests in this stage.

Compact live and comparison requests now omit migrated price rows. Structured replies bypass the legacy applicability and arithmetic parsers. The live wire, gap routing and comparison subset passed 48 tests with fake transports. Historical row-correction cases run under the rollback switch. The new default tests check refusal of those IDs, fallback, spoken answers and stateful clarification.

Both modes now use the SIMULATED local controller. Product evaluation constructs the app's actual compact provider. On fc4e16e recordings, the [rollback replay](../../bench/results-07k/rollback.json) reproduced all 308 parent replies. The legacy synthetic probes and reviewer cases each passed 8/8. The 147 positive controls had zero rejections and the 72 negative controls all passed. The 6,879 existing boundary checks passed. The first integration pass included 940 Python tests, 7 browser tests, 11 SIMULATED scenarios and a fake-provider socket run.

The [60 authored calls](../../tests/fixtures/query-cases.jsonl) contain 78 public turns. The [fixed transport](../../bench/results-07k/fixed.json) passed 78/78 with 8 clarifications and 70 matching streamed openings. Each expected query has independent expected tariff values, absence or missing field, and applicable arithmetic. Dry-run preparation replaced ambiguous grouped digits with spoken words and a possessive locker request with a neutral version because the existing privacy gate intercepted them. These variants remain limitations. No changes to that gate.

## What changed

[Architecture and query example](../ARCHITECTURE.md) describe the wire contract, state and rollback. The executable scope is all 117 rows whose product is fd, fcnr, transfer or locker. This includes three minimum or tenure rows beyond the 114 rate, fee and rent cells. Other named deposit products, account discounts and prose policies remain on their own path.

The three target families use no model prices or row IDs. Ordered alternatives remain separate even when both resolve to one cell. A wrong family, unknown field, invalid reference, conflicting retain, inconsistent age/category, currency mismatch or missing literal evidence prevents a price. Explicit query state is local to the call. An unavailable combination means the table does not publish it. The executor makes no decision about actual customer eligibility or physical locker stock.

## Offline validation and D-060

The [generated oracle](../../scripts/benchmark/query_edges.py) derives inputs and expected rows independently of the executor's matching function. It checks 1,020 deposit edge probes, 648 category, residency and withdrawal combinations, 3 other FD rows, 192 transfer probes and 60 rent probes. Counts include repeated boundary points. [Separate tests](../../tests/test_queries.py) exercise references, quantities on the same slab, revisions, refusals and the published senior threshold. [Wire tests](../../tests/test_live_correctness.py) check fallback, opening and final text, references, citations, clarifications and unavailability with the old condition parser disabled.

[Paired validation](../../bench/results-07k/replay.json) uses the permitted 07h response tapes. It has 97 call runs, 308 turn snapshots and two pilot singles without proposals excluded. Each row in the [comparison](../../bench/results-07k/comparison.jsonl) and [product](../../bench/results-07k/product.jsonl) files follows the column order in the summary. The recorded cell identifies the historical writer. The mock provider identifies the route used to consume its response in this replay. Neither is a new inference receipt.

| Check | Comparison | Product |
|---|---:|---:|
| R1 and R2, old-format price claims withheld | 68 | 68 |
| R2, answer turns | 116 | 116 |
| R3 and R4, acknowledged handoffs | 27 | 24 |
| R5, verification prompts / confirmation prompts | 25 / 5 | 25 / 5 |
| R6, validated agenda snapshots | 308 | 308 |
| R7, structurally complete calls | 97/97 | 97/97 |
| Mock primary / fallback responses | 237 / 0 | 237 / 1 |
| Fallback attempts / recovery attempts | 0 / 0 | 31 / 9 |

The [rollback](../../bench/results-07k/rollback.json) preserves every parent reply, citation set, kind, team and bank operation. Under the new contract the 68 incompatible proposals account for 67 answers becoming clarifications and one changed clarification. Five more answers relied on the old FD frame in a later tenure follow-up. That explains all 73 changed comparison replies. The product path changed those same replies and three further unsupported requests went from acknowledged handoff to clarification because the mock recovery could not establish absence. This accounts for all 76 product changes. No changed bank operations, premature closures or reads before verification.

Missing or suppressed tape responses simulate timeouts. One second recorded response was usable on the mocked Ember route. The nine missing-fact attempts have no recorded recovery vectors. Offline recovery failed closed in all nine, including two turns where Control still delivered the same read. These measurements cannot estimate live fallback incidence or prove semantic R1–R6. [Transport tests](../../tests/test_compare_writers.py) cover successful recovery and fallback independently.
