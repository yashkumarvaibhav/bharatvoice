# 07m · Inheritance before published defaults

## Progress

Started from b79f292 on task/07m-inherit. Captured 308 SIMULATED parent turn views from the permitted validation recordings for private comparison. Added structured inheritance, separate first-offer terms, explicit reset evidence, named choices and multilingual scripts.

The first push passed [CI 49805460212](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49805460212). Added ordered operand examples, explicit identical repeats on the planner wire and deterministic savings portions. The 83 focused tests passed, including checked stream openings. All 78 frozen turns passed with a fixed writer.

The first [paid run](../../bench/results-07m/luna.json) on d6cd3bd matched 72/78 final turns. The [runtime CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49806386523) passed. One total was wrong because the writer omitted the quantity and code assumed one unit. The revised executor withholds that total. Added wire tests for missing counts and 12 multilingual product scripts, plus a bounded class recheck against the same ledger. The original results remain visible.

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
