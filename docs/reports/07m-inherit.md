# 07m+ · Public queries, planning and spoken answers

## Progress

**D-060 remains open.** The [second paid pass](../../bench/results-07m/final/luna.json) matched 76/108 turns. The 60 original calls regressed to 57/78 from 77/78 in 07l. The [new calls](../../tests/fixtures/expanded-calls.jsonl) matched 19/30. No incorrect unit prices were observed in that pass. There was an incorrect choice of calculation, and some replies omitted requested information. The [offline result](../../bench/results-07m/final/fixed.json) of 108/108 cannot be substituted for the paid result.

Started from b79f292 on task/07m-inherit. Captured 308 SIMULATED parent turn views from the permitted validation recordings for private comparison. Added structured inheritance, separate first-offer terms, explicit reset evidence, named choices and multilingual scripts.

The first push passed [CI 49805460212](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49805460212). Added ordered operand examples, explicit identical repeats on the planner wire and deterministic savings portions. The 83 focused tests passed, including checked stream openings. All 78 frozen turns passed with a fixed writer.

The first [paid run](../../bench/results-07m/luna.json) on d6cd3bd matched 72/78 final turns. The [runtime CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49806386523) passed. One total was wrong because the writer omitted the quantity and code assumed one unit. The revised executor withholds that total. Added wire tests for missing counts and 12 multilingual product scripts. The original results remain visible.

## Stage 1 · Financial queries

[Implementation](../ARCHITECTURE.md#07m--call-history-repeated-items-and-savings-interest) and [generated scripts](../../tests/test_inherit.py) cover the three tariff families and published incremental savings schedules. A separately stored first offer can be continued as quoted. An unanswered query cannot introduce new defaults. A reset requires literal evidence. The latest group in each family survives eviction. Competing choices with different retained conditions get one named question.

[Product tests](../../tests/test_live_correctness.py) exercise a mislabelled new query across all three languages and four bases, two different transfers, missing counts and single-slab proposals. Bare numeric principals in synthetic scripts hit the existing privacy guard. Stage 1 used spoken words on the wire. Stage 6 addresses the numeric case. Code requires an explicit identical-repeat value on the writer wire. The frozen oracle still represents the same repeated items with an integer. The fixed transport wraps those counts without changing the 60 calls or the scoring labels.

[Executor](../../bench/results-07m/edges.json) passed 2,379/2,379 and [omissions](../../bench/results-07m/material.json) 496/496. [Fixed writer](../../bench/results-07m/fixed.json) matched 78/78 turns, with six necessary questions. Both synthetic suites passed 8/8. [Binding](../../bench/results-07m/binding.json) rejected 0/147 good proposals and caught all 72 bad ones. [Boundaries](../../bench/results-07m/boundaries.json) passed 6,879 checks.

### First paid pass on d6cd3bd

56/60 complete calls, 71/78 exact resolved queries, 72/78 matching replies, 65/69 price requests quoted, 64/65 quoted turns correct. Six questions were needed. Five asked for the intended field, one asked for a different field and four additional questions were unnecessary. English 27/30, Hindi 20/23, Hinglish 25/25. Text latency p50 1.901 s, p95 5.203 s. The [receipts](../../bench/results-07m/luna.json) cover 82 Luna low requests, USD 0.060284015. No other paid provider.

* Call 28 gave an uncertain repeat count, so the agent asked how many. Call 34 lost the direction and asked about that instead of the missing channel.
* Call 41 failed size validation twice. Without a saved base, the next two selections also failed. No prices were spoken.
* Call 45 omitted the number of lockers and gave one unit's ₹4,000 as the total for two. This violated R1. The next commit rejects an omitted count for a single priced total before playback and provides a bounded retry with the validation key. The earlier 07l score was 77/78. The first 07m pass regressed.

The expanded brief superseded the proposed 22-call paid recheck. No such requests were sent. The remaining pass is reserved for the expanded fixtures.

Stage 1 completed at bca4f1e. [Paired replays](../../bench/results-07m/replay.json) passed 97/97 calls and all 308 agenda checks per mode. Both [comparison](../../bench/results-07m/comparison.jsonl) and [product](../../bench/results-07m/product.jsonl) match the 07l records except for the baseline-dependent change flag. The 68 recorded legacy price proposals still require new queries. Product replay exercised 31 mock fallback attempts and nine missing recovery responses. The [rollback](../../bench/results-07m/rollback.json) matched all 308 parent replies and bank operations. Two pilot singles had no proposals. These mechanical checks cannot establish semantic accuracy.

## Stage 2 · Strict planning

The [compact prompt](../../dialogue/probe.py) puts the role, ten principles, query semantics and 14 examples ahead of the KB. Reply language, evidence, member references and history vary after the stable prefix. Whitespace counts excluding the schema, KB and variable context were 1,170 at b79f292 and 1,411 at bca4f1e. The new compact prefix has 551 words. The [test](../../tests/test_prompt_cache.py) pins the original directory and entire KB suffix separately from the changed instruction hash.

The [closed schema](../../dialogue/plan_schema.py) uses OpenAI [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) for the structured product and comparison paths. Every object requires every field and forbids extras. Conditions are lists of name/value/evidence records because a dynamic dictionary would violate that contract. The adapter lowers these to the existing typed executor, rejecting duplicate fields. Code tables own private projections and team destinations. The historical rollback and old recording reader retain their wire shape for comparability. The fallback transport was mocked. No paid pass here.

Gate passed 102 tests across strict serialization, cache bytes, answer flow, writer comparison and the product adapter. Ruff passed. Stage 1 runtime [CI 49807552194](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49807552194) also passed.

## Stage 3 · Small option sets

The [option selector](../../dialogue/options.py) checks product, attribute, effective date and fixed conditions, then varies one named dimension. It reads two or three compatible published rows together with their sources. Conflicts and larger sets ask for a distinction. An explicit all-values field in a structured lookup expands against that field's finite domain. Ordinary omissions still use the material-field rules. The feature has no action path.

The [option cases](../../tests/test_public_options.py), strict plan, material selection, executor, inheritance, agenda and live adapter suites passed 150 tests. Ruff passed. The new tests cover first and later fees, two account variants, unspecified versus both directions and larger or mixed sets.

## Stage 4 · Spoken language and handoffs

The [speech checks](../../dialogue/spoken.py) run after validation of the original passage. Non-English prose must pass the language, number, polarity and qualifier checks before playback. A failed check withholds the proposal. Local templates translate common tariff phrases while retaining the cited product names and prices. The code cannot prove arbitrary translations semantically equivalent. Proper names, banking acronyms and some technical terms remain in English.

The [call plan](../../control/conversation.py) speaks localized topics. The durable summary is still available to the receiving team, and the [adapter](../../control/local.py) no longer prefixes it to the spoken receipt. Verification, consent, writes and queue receipt checks are unchanged. One regression test caught a loss of specificity in the English UPI cooling period wording. Preserved that term.

Gate passed 215 tests covering localized speech, options, inheritance, live adapter, transfer, queue and conversation behavior. Ruff passed.

## Stage 5 · One bounded repair

Before accepting a strict proposal, [validation](../../dialogue/repair.py) checks member selection, contradictory business conditions, exact quote spans and cell existence on a copy. For a parsable failure the existing second attempt receives only the field, schema path or controlled description of the unavailable member. No extra deadline, unchecked model body, proof or private state is added. An unavailable query cannot be repaired by discarding its conditions. Unresolved choices stay with the caller. Legacy tapes retain the original contract. Transport failures and truncated JSON keep the normal clean fallback.

The schema, live adapter, comparison, streaming, localized speech, query and inheritance suites passed 183 tests and Ruff. A failed first run exposed an appended correction for non-JSON input. The writer now restricts that feedback to parseable content. [Tests](../../tests/test_plan_schema.py) challenge a non-callable term in three languages and an injected schema error.

## Stage 6 · Public coverage, routing and privacy

[Routing](../../dialogue/routing.py) uses the caller's product and a closed topic-to-team table. Ambiguous follow-ups retain call context. General fees and penalties remain public, including per-transaction charges. [Control](../../control/conversation.py) processes checked public answers before verification. The first cited public opening can follow a personal part in the proposal. A missing public span can trigger the same bounded repair. No capability was added to the planner.

The [redaction gate](../../dialogue/session.py) still vetoes secrets and identifiers. It normalizes explicitly denominated public amounts, including grouped foreign principals, before checking digit runs. Bare unmarked runs stay protected. It never sends stored customer fields or verification inputs. [Regression tests](../../tests/test_expanded_calls.py) cover scope, currency, omissions, unsupported topics and a percentage with its ceiling. In the first fixed run an AMB shortfall penalty was replaced by a minimum balance. The [selector](../../dialogue/bound.py) now keeps charging rules distinct from the balance used as their basis.

The [30 new synthetic calls](../../tests/fixtures/expanded-calls.jsonl) contain ten scenarios per language. These are single-turn product checks. Mixed cases require a checked opening and verification in order. They stop at verification. The older set retains its independent values and exact reply, citation and opening checks. The extended scorer checks the expected disposition, required facts, source subset, language, optional team and ordering. It cannot certify general semantic fidelity. Both sets use the SIMULATED adapter.

### Deviations and measurements

The strict schema is transmitted separately. The final [stable compact prompt](../../bench/results-07m/final/prompt.json) has 637 whitespace-separated words. The schema adds 6,298 compact UTF-8 bytes. To keep the combined input affordable, [compact retrieval](../../kb/compact.py) budgets 6,200 bytes for one structured request and 10,000 for multiple requests, preserving section boundaries and falling back to the previous window if no group fits. This can reduce recall for non-tariff questions. The executor still searches the entire pinned table. The original KB and price publication are unchanged. The old JSON-object reader remains for recorded proposals and rollback.

The [comparison](../../bench/results-07m/final/comparison.jsonl) and [product](../../bench/results-07m/final/product.jsonl) replays passed 97/97 calls and 308 agenda snapshots each. All bank operations were unchanged. Neither had premature closure or a read before verification. Both match stage 1 on all recorded columns except the flag comparing wording to the historical baseline. [Rollback](../../bench/results-07m/final/rollback.json) matched all 308 kinds, teams, citation sets and bank operations. The 27 reply changes coincide with the 27 acknowledgements. The actual provider in both replays was mocked. The two pilot turns without proposals are excluded.

### Second pass checkpoint and continuation

The expanded pass started with a 581-word prefix and a schema requiring reference, reset and alternative slots on every query. The first four calls produced eight clarifications instead of answers. Fifteen of the sixteen validation failures reported a reference error and one reported currency. These diagnostics identify the failed checks. They cannot establish the raw model output. The run stopped on a completed call boundary with all 98 requests across both passes settled at USD 0.066670105.

The 602-word continuation used a revised [schema](../../dialogue/plan_schema.py) that makes new, compare, revise, retain, return and reset distinct shapes. New operands cannot carry an accidental prior reference. Common fields are repeated per option on the wire. All 78 old oracle turns now pass through this same strict serializer in the fixed check. The 30 new cases retained their original caller words and expected outcomes. Only their fixed lookup serialization changed. The continuation verifies the saved receipts and ledger, appends to the same file, and skips the four completed calls. The first eight misses remain counted. This makes the expanded pass a mixed-version measurement.

At the end of call 41, a third timeout paused the runner. The private ledger held USD 0.009533250 for the three missing receipts. The continuation verified the exact 55 recorded turns, including every miss, and reconstructed the original field denominators. It started at call 42. The aggregate cap includes the full reservations. No synthetic turn was resubmitted to improve a score. The runner now requires an exact checkpoint digest and call boundary before continuing. The added resume test checks that a split call or a ledger ignoring outstanding reservations prevents continuation. The planner, KB and runtime did not change at this boundary.

### Stage checkpoints

| Step | Commit | GitHub Actions |
|---|---|---|
| 1 | bb149b7 | [49808216556](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49808216556) |
| 2 | 846f4e1 | [49808673796](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49808673796) |
| 3 | 735b2f7 | [49809144198](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49809144198) |
| 4 | 69756f4 | [49809930004](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49809930004) |
| 5 | cc1402a | [49810284181](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49810284181) |

The delivery message supplies the final stage 6 commit and its own CI run. The earlier failed transport and evidence checks are included in the results below.

### Final offline gate

All 1,093 Python tests, Ruff checks, seven browser tests, eleven SIMULATED integration scenarios and the fake socket check passed. Both offline probe sets passed 8/8. The [gates](../../bench/results-07m/gates.json), [executor](../../bench/results-07m/final/edges.json), [omissions](../../bench/results-07m/final/material.json), [boundaries](../../bench/results-07m/final/boundaries.json), [binding](../../bench/results-07m/final/binding.json) and [paired replay](../../bench/results-07m/final/replay.json) retain the stage 1 counts. The [fixed strict plans](../../bench/results-07m/final/fixed.json) passed 108/108, including six necessary questions and no unnecessary ones. The test writer provides the expected interpretations, so this measures execution and delivery.

### Reproduction

Use the frozen environment, a dedicated PostgreSQL 16 test database with pgvector in `DATABASE_URL`, and the local approved index in `BV_KB_DSN`. The private baseline is the b79f292 turn snapshot described above. Only the permitted 07h validation recordings are required for replay. The synthetic tests use no network.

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
uv run --frozen python -m scripts.benchmark.query_fresh --expanded
uv run --frozen python -m scripts.benchmark.correctness_replay --baseline "$PRIVATE_BASELINE"
uv run --frozen python -m scripts.benchmark.query_replay --baseline "$PRIVATE_BASELINE"
```

The paid command used `python -m scripts.benchmark.query_fresh --expanded --paid` outside CI, with one append-only checkpoint and the same private SQLite ledger. The completed checkpoint cannot be repeated. The compact live adapter used the demo credential with Luna low. Meta was disabled for paid calls and mocked offline. There were no paid embeddings, speech, AWS operations or deployments. The smoke measures text latency including retrieval and Control. Spend uses recorded tokens and reservation accounting without a dashboard reconciliation.

## Expanded Luna pass

The [aggregate counts](../../bench/results-07m/final/summary.json) include the eight misses before the first checkpoint. Each of 90 calls was attempted once in this pass. The first four calls used the earlier strict shape. The remaining 86 used the revised shape and matched 76/100 turns. There is no single-version paid repeat. A complete call requires every scored turn to match.

| Set | Complete calls | Strict final matches | Needed questions matching / required | Extra questions | p50 / p95 text latency |
|---|---:|---:|---:|---:|---:|
| Original | 47/60 | 57/78 | 3/6 | 16 | 2.847 / 7.607 s |
| Added | 19/30 | 19/30 | 0/0 | 5 | 2.415 / 5.140 s |
| Combined | 66/90 | 76/108 | 3/6 | 21 | 2.714 / 7.482 s |

All six turns requiring questions got one. Three did not match the expected field and rendering. Together with 21 unnecessary questions this accounts for 27 clarifications. English matched 24/40, Hindi 24/33 and Hinglish 28/35. The sample does not establish language parity.

### Review of misses

- Original calls 1–4 account for eight initial clarification misses. Call 8 failed duration validation twice. Call 30 lost a repeat count and the retry timed out. Calls 17, 33 and 47 asked questions without a validated base for the expected currency, direction or category. The replies to the questions in calls 33 and 47 failed channel or size validation. Call 41 lost all three turns after an invalid size, with the last retry timing out. Call 49 failed location category validation. These labels cannot distinguish bad values from bad evidence spans.
- Call 45 gave the right two-locker total of ₹8,000 with a different calculation tag and wording. Call 53 gave the two correct rents of ₹4,000 and ₹10,000 and then a difference of ₹6,000 when the combined ₹14,000 was requested. This is a wrong operation. Of the 69 original price requests, 53 received prices and 51 of those matched exactly. The three publication exclusions matched.
- New calls 61–66 missed the complete schedules or account comparisons. Calls 62 and 63 spoke only the initial waiver and omitted the later ₹349 fee. The other four clarified. Call 68 clarified when the Hindi query did not retrieve the intended passage. Call 73 routed to Accounts & Deposits instead of stating the published exclusion.
- New call 79 returned the correct FD minimum before verification using a different approved passage, casa-p949. It failed the frozen source check. Calls 80 and 81 reached verification without the required public FD answer. All three currency cases, three mixed transfer cases, three percentage-and-cap cases and three Payments handoffs passed.
- Review compared every nonmatching price opening with the published rows. No wrong unit price was found in either set in this pass. The incomplete initial waivers and wrong calculation above are material failures even with accurate individual prices.

### Changes after the paid pass

The final code completes paired initial and subsequent prices even when the planner identifies only one period, avoids computing an unsolicited difference for plain rent or fee lookups, and requests an explicit calculation type. An unresolved public clause alongside a personal intent now qualifies for bounded repair. Local templates cover simple published minimum and maximum amounts in translated speech. Added Hindi retrieval vocabulary. [Option tests](../../tests/test_public_options.py) and [multilingual mixed-turn tests](../../tests/test_live_correctness.py) exercise these changes offline. They do not guarantee that the planner will select the right arithmetic or answer every public question. The two-pass limit precludes another paid measurement.

### Cost

[Token receipts](../../bench/results-07m/final/luna.json) and [ledger counts](../../bench/results-07m/final/summary.json) reconcile across both passes. Luna low issued 215 requests including retries. The 212 receipted requests account for 968,773 input tokens and 36,475 output tokens. The initial pass cost USD 0.060284015. The second recorded USD 0.064467365 plus three outstanding reservations. Across the round, confirmed token cost is **USD 0.124751380**. Timeouts in calls 6, 30 and 41 reserve another USD 0.009533250, so the conservative total is **USD 0.134284630**, leaving **USD 0.015715370** of USD 0.15. The forecast field is an extrapolation with 30% headroom. The ledger enforces the ceiling per attempt. No further paid pass is authorized.
