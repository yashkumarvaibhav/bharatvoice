# 07k · Structured public queries

## Progress

Started on fc4e16e. Captured 308 parent turn views privately from the permitted validation recordings. The [offline executor](../../dialogue/query_executor.py) passed [1,923 generated checks](../../bench/results-07k/edges.json) over 117 distinct rows in the pinned SIMULATED publication. No provider requests in this stage.

Compact live and comparison requests now omit migrated price rows. Structured replies bypass the legacy applicability and arithmetic parsers. The live wire, gap routing and comparison subset passed 48 tests with fake transports. Historical row-correction cases run under the rollback switch. The new default tests check refusal of those IDs, fallback, spoken answers and stateful clarification.

Both modes now use the SIMULATED local controller. Product evaluation constructs the app's actual compact provider. On fc4e16e recordings, the [rollback replay](../../bench/results-07k/rollback.json) reproduced all 308 parent replies. The legacy synthetic probes and reviewer cases each passed 8/8. The 147 positive controls had zero rejections and the 72 negative controls all passed. The 6,879 existing boundary checks passed. The first integration pass included 940 Python tests, 7 browser tests, 11 SIMULATED scenarios and a fake-provider socket run.

The [60 authored calls](../../tests/fixtures/query-cases.jsonl) contain 78 public turns. The [fixed transport](../../bench/results-07k/fixed.json) passed 78/78 with 8 clarifications and 70 matching streamed openings. Each expected query has independent expected tariff values, absence or missing field, and applicable arithmetic. Dry-run preparation replaced ambiguous grouped digits with spoken words and a possessive locker request with a neutral version because the existing privacy gate intercepted them. These variants remain limitations. No changes to that gate.
