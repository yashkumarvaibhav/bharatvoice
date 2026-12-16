# 07k · Structured public queries

## Progress

Started on fc4e16e. Captured 308 parent turn views privately from the permitted validation recordings. The [offline executor](../../dialogue/query_executor.py) passed [2,379 generated checks](../../bench/results-07k/edges.json) over 117 distinct rows in the pinned SIMULATED publication. No provider requests in this stage.

Compact live and comparison requests now omit migrated price rows. Structured replies bypass the legacy applicability and arithmetic parsers. The live wire, gap routing and comparison subset passed 48 tests with fake transports. Historical row-correction cases run under the rollback switch. The new default tests check refusal of those IDs, fallback, spoken answers and stateful clarification.

Both modes now use the SIMULATED local controller. Product evaluation constructs the app's actual compact provider. On fc4e16e recordings, the [rollback replay](../../bench/results-07k/rollback.json) reproduced all 308 parent replies. The legacy synthetic probes and reviewer cases each passed 8/8. The 147 positive controls had zero rejections and the 72 negative controls all passed. The 6,879 existing boundary checks passed. The first integration pass included 940 Python tests, 7 browser tests, 11 SIMULATED scenarios and a fake-provider socket run.

The [60 authored calls](../../tests/fixtures/query-cases.jsonl) contain 78 public turns. The [fixed transport](../../bench/results-07k/fixed.json) passed 78/78 with 8 clarifications and 70 matching streamed openings. Each expected query has independent expected tariff values, absence or missing field, and applicable arithmetic. Dry-run preparation replaced ambiguous grouped digits with spoken words and a possessive locker request with a neutral version because the existing privacy gate intercepted them. These variants remain limitations. No changes to that gate.

## What changed

[Architecture and query example](../ARCHITECTURE.md) describe the wire contract, state and rollback. The executable scope is all 117 rows whose product is fd, fcnr, transfer or locker. This includes three minimum or tenure rows beyond the 114 rate, fee and rent cells. Other named deposit products, account discounts and prose policies remain on their own path.

The three target families use no model prices or row IDs. Ordered alternatives remain separate even when both resolve to one cell. A wrong family, unknown field, invalid reference, conflicting retain, inconsistent age/category, currency mismatch or missing literal evidence prevents a price. Explicit query state is local to the call. An unavailable combination means the table does not publish it. The executor makes no decision about actual customer eligibility or physical locker stock.

## Offline validation and D-060

The [generated oracle](../../scripts/benchmark/query_edges.py) derives inputs and expected rows independently of the executor's matching function. It checks 1,020 deposit edge probes, 648 category, residency and withdrawal combinations, 3 other FD rows, 192 transfer probes and 60 rent probes. It also exercises a comparison, revision, return and retention for each of the 114 prices, adding 456 checks. Counts include repeated boundary points. [Separate tests](../../tests/test_queries.py) exercise references, quantities on the same slab, revisions, refusals and the published senior threshold. [Wire tests](../../tests/test_live_correctness.py) check fallback, opening and final text, references, citations, clarifications and unavailability with the old condition parser disabled.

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

## Luna low, fresh cases

**D-060 remains open.** The [single paid run](../../bench/results-07k/luna.json) used the frozen [fixtures](../../tests/fixtures/query-cases.jsonl) on the public text path after [CI 49788017049](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49788017049) passed on 008383f. There were 45 single-turn and 15 multi-turn calls. The three languages account for 21, 20 and 19 calls respectively. All use self-authored synthetic requests. No protected data, grading inputs or sealed examples were used. Each of the 78 turns got one Luna low response, including all 61 answer openings. No retries, fallback, embeddings, AWS, speech providers or deployments.

| Slice | Exact resolved query | Strict final answer | Clarifications | Quoted prices correct / prices requested, by turn |
|---|---:|---:|---:|---:|
| English | 19/30 | 25/30 | 7 | 22/27 |
| Hindi | 18/23 | 21/23 | 5 | 17/19 |
| Hinglish | 19/25 | 21/25 | 5 | 19/21 |
| Deposit | 19/26 | 20/26 | 7 | 16/20 |
| Transfer | 21/26 | 25/26 | 4 | 22/23 |
| Locker | 16/26 | 22/26 | 6 | 20/24 |
| All | 56/78 | 67/78 | 17 | 58/67 |

All 58 price-bearing turns matched the expected values, readback, citations, and applicable calculations. Nine price requests instead received a clarification. Of eight expected clarifications, seven asked for the intended field. All three exclusions were correct, but one omitted a stated qualifier. Strict final match was 85.9%, with 51/60 complete calls. Price coverage was 86.6%, below the interim 95% target. This finite set cannot certify R1. The automated match is to the checked rendering of the expected query plus independently authored tariff values, conclusions or expected missing fields. It is insensitive to alternative evidence spans if supported. It cannot independently grade naturalness or catch defects common to both renderings.

**Field agreement was 549/671.** The [scorer](../../scripts/benchmark/query_fresh.py) compares ordered, resolved fields after applying the same call's references. Per-member values, reference and retained keys each count separately. The alternatives field counts cardinality. A rejected query gets no credit for any expected field. Extra fields count as differences. Thus these are end-to-end slot scores, including validation failures. They do not measure raw model extraction alone. No model explanations or rejected raw proposals were retained.

| Field | Matched | Field | Matched | Field | Matched |
|---|---:|---|---:|---|---:|
| Family | 68/78 | Operation | 58/78 | Fact | 68/78 |
| Alternatives | 68/78 | Reference | 10/19 | Retained keys | 10/19 |
| Amount | 47/53 | Tenure | 22/28 | Quantity | 5/10 |
| Residency | 22/28 | Currency | 6/6 | Callable | 15/21 |
| Category | 11/18 | Age | 2/2 | Channel | 27/29 |
| Direction | 28/29 | Locker size | 27/32 | Location category | 27/32 |
| Locker attribute | 28/33 | | | | |

Nine correctly answered comparisons differed in operation tag. Five extra quantity fields specified a single unit. These include two of those comparisons. A further correct clarification lacked a valid stored query. These account for the eleven correct final turns with query mismatches.

### Every strict final miss

Numbers here index the new synthetic fixture only. No request-specific repair was added.

- Calls 2 turn 2 and 8 turn 1 failed tenure validation on an increment and a comparison. No rate was spoken.
- Call 3 turn 3 failed to return to the original deposit. The preceding withdrawal-rights revision succeeded.
- Call 6 turn 1 correctly excluded the term from the NRE schedule. The readback lacked the regular category.
- Call 9 turn 1 asked about tenure instead of principal. The subsequent amount alone left residency unresolved on turn 2.
- Call 33 turn 1 asked for direction correctly but left no validated base. Turn 2 then asked for the channel.
- Call 41 turns 2 and 3, call 44 turn 2 and call 47 turn 2 failed reference validation. This covers selecting one member, switching to its partner, summing a subset and completing a partial query. The recorded rejection labels identify the failed check. They do not establish whether the underlying error was the evidence, shape or interpretation.

### Cost and latency

The first receipt projected USD 0.067448745 for all 78 turns with 30% headroom. A one-use, private SQLite ledger reserved cold input including a possible cache-write premium and maximum completion before each request. All 78 settled charges reconcile to 52,941,220 nanodollars. Input 388,398 tokens including 10,732 cached reads and 377,432 writes, output 11,263. The [usage receipt](../../bench/results-07k/luna.json) gives **USD 0.05294122 spent and USD 0.14705878 remaining** of the round ceiling. No unreceipted reservations or additional provider calls. This is receipt-based usage, without dashboard reconciliation.

Text latency including retrieval and Control was 1.979 s p50 and 3.471 s p95. At the 07j planning rate of ₹92.33/USD, writer cost was ₹0.06267 per turn. The [existing assumptions](../../scripts/benchmark/compare_writers.py) project ₹1.612 per connected minute at 2.5 writer turns per minute, with carrier rounding, infrastructure, speech allowances and contingency. The sample had no fallback or recovery charges. Actual connected voice cost and production fallback frequency remain unmeasured.

## Deviations and reproduction

- Kept the providers' existing JSON-object transport so public queries, ordinary prose, personal intents and actions can coexist in the same completion. Closed Pydantic objects and table-specific type, evidence and reference checks enforce the language in code. There is no provider-side strict schema guarantee. A failed field can discard an otherwise useful partial proposal.
- The compact planner can no longer be given a parsed current-turn frame before it decides which parts are queries. Other families keep the old checker after planning. This can change their retrieval ranking. The historical whole-publication fixture runner retains 07j behavior. Both configured comparison modes and the app enable structured queries. Two historical wire tests now explicitly select rollback. The reviewed price and refusal expectations remain unchanged.
- The 07h responses cannot measure new query generation. Replayed them without inventing translations or recovery answers and separately measured the new path with fixed and fresh outputs. The paid run used the demo key and Luna only. The comparison harness can still exercise real failover when independently authorized and configured.
- After the paid run, offline review found that the currency question for an unspecified FCNR currency also listed INR. This affected the shared rendering used to score call 17. The final version limits that list to the four published currencies and avoids a rupee label for a sub-minimum amount of unspecified currency. [Regression](../../tests/test_queries.py) and all 78 fixed turns passed again. The paid score above is the original automated result, with this wording defect disclosed. No paid retest.
- To rerun, use isolated PostgreSQL with pgvector in `DATABASE_URL` and the approved local index in `BV_KB_DSN`. Use the permitted private recordings only. The optional baseline is private JSONL of key and turn pairs captured with `correctness_replay.replay()` on fc4e16e, keyed by folder, cell name, call ID and zero-based turn index.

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
uv run --frozen python -m scripts.benchmark.query_edges
uv run --frozen python -m scripts.benchmark.query_fresh
uv run --frozen python -m scripts.benchmark.query_replay --baseline "$PRIVATE_BASELINE"
```

For separately authorized inference, `scripts.benchmark.compare_writers --path comparison` selects a fixed writer and disables recovery and fallback. `--path product` uses the live Luna low compact provider with the original 6.8-second shared deadline, bounded recovery and configured Ember fallback. See `--help` for required inputs, private output and budget. The paid fixture command was `.venv/bin/python -m scripts.benchmark.query_fresh --paid` outside CI.

The line below identifies the paid runtime checkpoint. The final delivery SHA and its own CI run are reported in the handoff.

07k DONE 008383f2b8c48ea0dceb1802f8ddd3b128dee696 CI 49788017049
