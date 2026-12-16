# 07l · Clarify only material differences

## Progress

Started from e0d7290 on the existing task/07k-structured-query branch. Preserved the 308 permitted validation views privately before changing the runtime. The [original executor suite](../../bench/results-07l/edges.json) passed 2,379 checks. The [new omission suite](../../bench/results-07l/material.json) passed 496 checks across the four published products. The first focused set passed 45 tests. No provider calls at this stage.

The 60 synthetic calls and their structured queries stay fixed. Two 07k labels required questions that D-089 now expressly rules out. Call 9 turn 1 now expects the one applicable callable rate of 7.10% without an amount. Call 18 now expects the regular 7.00% offer with the senior alternative. The previous results remain in [07k](07k-structured-query.md).

The [fixed writer replay](../../bench/results-07l/fixed.json) passed all 78 turns with six required questions. The compact provider now checks nested query validity on a private copy of the public state before accepting a response. The 24 live adapter tests passed, including empty output, invalid query fallback, shared timeout, conflicting conditions and the no-price fallback after two invalid responses.

CI 49794898379 caught two outage-copy regressions. The exhausted-provider message now acknowledges the outage and asks one next-step question in the caller's language. Both previously failing tests passed locally, including the mixed verified read.

## Decision rules

The [selector](../../dialogue/material.py) checks the known conditions and minimum deposit before trying defaults. No compatible row means a publication gap. A single price and unit across the remaining candidates means no question. The executor cites all matching slabs and includes that common value only once per requested alternative in the calculation. For example, the two USD FCNR amount bands for two years publish the same rate. Three inward transfer channels all publish nil.

The specified standard offer is domestic, regular and callable where those columns exist. This is a conversational default under D-089, not a customer classification. Readback names the offer. A stated age uses the published senior threshold. A different senior or eligible non-callable rate can be described by one computed percentage-point difference with sources for both rows. Explicit uncertainty is never replaced with a default. Defaulted fields stay out of retained caller evidence.

When the compatible prices differ, a field matters if its possible values lead to different sets of prices. Ask one [localized question](../../dialogue/query_questions.py) about that distinction. Examples include the direction of a transfer, the relevant amount bands, the available currencies or the category of a branch. An omitted count leaves a single unit. An explicitly uncertain count matters for a nonzero total. The [omission oracle](../../scripts/benchmark/material_edges.py) covers 180 default selections, 144 invariant outcomes and 172 material questions. [Additional tests](../../tests/test_material.py) cover age after defaulting, non-default uncertainty, equal-slab arithmetic and localized options.

## Writer failures

An outer JSON object could pass parsing while its nested query failed later. The [writer](../../dialogue/cache_writer.py) now validates those fields against temporary call state before accepting the attempt. Lossless envelope, unit, case and evidence-pair variants are accepted. The prompt includes exact selectable member references. Invalid responses follow the existing bounded retry policy. When configured, Ember gets up to 2.8 seconds reserved within the eight-second shared deadline, replacing the earlier 6.8 seconds with at most two seconds reserved. A terminal invalid single query can still ask a targeted question. An age/category conflict is a caller distinction and does not trigger silent reinterpretation. No provider can commit a failed attempt to the book, execute a bank operation or publish an unchecked opening.

The [mock transport tests](../../tests/test_live_correctness.py) reproduce timeouts, empty JSON and malformed nested queries and exercise successful failover. These are verified failure paths. The withheld sealed data cannot establish their relative incidence here. A complete outage acknowledges unavailability and offers a choice without asking for repetition. No new automatic handoff was added.

## Offline gates and comparison

[Local checks](../../bench/results-07l/gates.json) passed 961 Python tests, Ruff, seven browser tests, eleven SIMULATED integration scenarios and the fake-provider socket check. Both synthetic and reviewer suites passed 8/8. The [binding checks](../../bench/results-07l/binding.json) rejected zero of 147 good proposals and caught all 72 bad ones. The [legacy boundary suite](../../bench/results-07l/boundaries.json) passed 6,879 checks including 1,935 incompatible proposals.

[Replay](../../bench/results-07l/replay.json) used only the permitted validation recordings. Each mode passed R7 on 97/97 calls with 308 agenda snapshots, no premature closures, no unverified reads and unchanged bank operations. Both sets of per-turn records match their 07k counterparts on every column except the flag comparing reply wording to the historical path. The [comparison route](../../bench/results-07l/comparison.jsonl) disabled recovery and fallback. The [product route](../../bench/results-07l/product.jsonl) attempted 31 mocked fallbacks and nine missing-fact recoveries. Only one second response was on tape and the recordings had no recovery embeddings. All nine missing-fact attempts failed closed. Two pilot singles lacked proposals. Both modes still withhold 68 legacy row proposals. These recordings cannot measure the quality of fresh query generation.

The [rollback check](../../bench/results-07l/rollback.json) compares like-for-like 07j-style rendering on e0d7290 and the new build. Of 308 turns, all retained their kind, team, operations and citations. The 27 wording changes are 21 blocked clarifications and six reads with a deferred public processing failure. Relative to that same historical path, comparison has 99 changed replies and product has 102. Each mode has 26 additional differences from the [07k comparison](07k-structured-query.md) because of the new outage message on turns whose replies previously matched.

## Smoke protocol

[CI 49799028001](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49799028001) passed on ed60cc0 before inference. The [runner](../../scripts/benchmark/query_fresh.py) pins the fixture SHA-256, loads the demo credential only for paid mode and disables Meta and embeddings. It admits only Luna low compact. Both the daily and cumulative ledger ceilings are USD 0.10. It reserves cold input, possible cache writes and maximum output before each call. The pilot projected USD 0.070870995 for 78 turns with a 30% allowance. There is no separate pilot charge.

The dataset is the same 45 single-turn and 15 multi-turn calls used for 07k. A comparison of both fixture versions confirmed that all 78 utterances, expected query objects and computations were identical. Of the two changed answer labels, one previously received a wrong question and one previously received an expected clarification. Under D-089 the old run would therefore have 11 unnecessary questions, compared with nine under the old rubric. The two published comparison points are reported separately. These calls are a development regression set. They provide no new sealed score.

The strict final check compares the full reply, kind, citations and any streamed opening with the rendering of the expected query. The expected tariff values, calculation, missing field or exclusion are specified independently in the fixture. Field scores count the union of expected and actual normalized keys, by ordered member, including references, retained keys, operation and alternative count. An unaccepted query scores no fields. Explicit unit counts and differing operation tags can lose field credit even when the resulting answer is identical. This checks interpreted values after validation. It does not grade the precise span wording or provide an independent assessment of speech quality.

## Paid results

The [Luna receipts](../../bench/results-07l/luna.json) show **77/78 exact final replies (98.7%), 59/60 complete calls, 73/78 exact queries and 651/672 matching fields (96.9%)**. All 71 answer openings matched. Six necessary questions named the expected field. One additional question was unnecessary. This is down from nine in the [original 07k measurement](../../bench/results-07k/luna.json), or eleven when applying the new expectations to the old replies.

| Slice | Exact query | Exact final reply | Price turns matched / requested | Necessary / unnecessary questions |
|---|---:|---:|---:|---:|
| English | 27/30 | 30/30 | 27/27 | 2 / 0 |
| Hindi | 21/23 | 22/23 | 18/19 | 3 / 1 |
| Hinglish | 25/25 | 25/25 | 23/23 | 1 / 0 |
| Deposits | 25/26 | 25/26 | 21/22 | 1 / 1 |
| Transfers | 25/26 | 26/26 | 23/23 | 3 / 0 |
| Lockers | 23/26 | 26/26 | 24/24 | 2 / 0 |
| Total | 73/78 | 77/78 | 68/69 | 6 / 1 |

| Field | Matched | Field | Matched | Field | Matched |
|---|---:|---|---:|---|---:|
| Family | 77/78 | Operation | 76/78 | Fact | 77/78 |
| Alternative count | 77/78 | Reference | 19/19 | Retained keys | 19/19 |
| Amount | 51/53 | Tenure | 26/28 | Quantity | 5/11 |
| Residency | 26/28 | Currency | 6/6 | Callable | 19/21 |
| Customer category | 16/18 | Age | 2/2 | Channel | 29/29 |
| Direction | 29/29 | Locker size | 32/32 | Location category | 32/32 |
| Locker attribute | 33/33 | | | | |

R1 and R2 on this set show zero wrong prices in 68 quoted turns, 68/69 price coverage, and all three correct exclusions. In synthetic call 8, both attempts failed tenure validation for a Hindi senior FD comparison. The executor withheld the rates and asked for tenure. The validation label alone cannot distinguish a malformed term from invalid span evidence. Call 9 recovered on its second attempt. No deadline or empty-response failures occurred in the paid run. Calls 24, 53 and 57 had six additional explicit unit quantities, and call 41 turn 3 differed in operation tag. Those four final replies were exact. The sample does not independently establish the full D-060 bar, particularly R3–R6.

Latency from the text step through Control was 1.860 s p50 and 4.250 s p95. The ledger and token receipts agree on 80 Luna low requests including two same-provider retries with Meta disabled. There were 420,173 input tokens, 21,261 cache reads, 398,672 cache writes and 10,498 output tokens. **USD 0.05531961 spent, USD 0.04468039 left** with no unresolved reservations. This is token-based accounting without a dashboard reconciliation. The [07j planning assumptions](../../scripts/benchmark/compare_writers.py) give ₹0.06548 per turn at ₹92.33/USD and a projection of ₹1.620 per connected minute at 2.5 turns per minute. Voice costs and provider fallback frequency are unmeasured. The paid smoke used no embeddings, Meta, audio, AWS or deployment.

## Reproduction

Use the frozen Python environment, Node and an isolated PostgreSQL 16 database with pgvector. Point `BV_KB_DSN` at the local approved index. Use only the permitted 07h validation tapes. The optional baseline contains private lines of key and turn pairs from `correctness_replay.replay()` on e0d7290, keyed by folder, run name, case ID and zero-based turn.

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
uv run --frozen python -m scripts.benchmark.material_edges
uv run --frozen python -m scripts.benchmark.query_fresh
uv run --frozen python -m scripts.benchmark.correctness_replay --baseline "$PRIVATE_BASELINE"
uv run --frozen python -m scripts.benchmark.query_replay --baseline "$PRIVATE_BASELINE"
```

The last two commands produce private intermediate results. The committed files omit caller text and protected data. The paid run used `.venv/bin/python -m scripts.benchmark.query_fresh --paid` once outside CI. The runtime SHA below was tested before inference. The handoff gives the final evidence commit and its own CI run.

07l DONE ed60cc04857921d9eb1aec0fa737dd25fc019e0d CI 49799028001
