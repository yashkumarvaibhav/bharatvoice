# BharatVoice call planning · 07m

All banking, identity verification, card changes, audit events and queues are SIMULATED. The public product corpus is independent of the customer workbook.

## 07m+ · Planning and delivery

The compact path sends one fixed [role and planner prompt](../dialogue/probe.py) and one versioned schema before the variable public evidence and conversation. [Strict plans](../dialogue/plan_schema.py) contain ordered public evidence or lookup parts, personal projections, explicit actions, topic-labelled gaps and questions with options. A lookup uses records such as `{"name":"quantity","value":{"identical":3},"evidence":"three times"}`. The adapter converts these to internal value/evidence pairs before validation. The earlier examples below illustrate that internal form.

The [validator](../dialogue/repair.py) checks a temporary query book. A parsable invalid proposal can use the remaining writer attempt with a closed diagnostic. An invalid repair cannot change a non-callable offer to a callable one. A checked comparison across a single dimension can return [two or three options](../dialogue/options.py) together. Missing information still follows the materiality rule.

The [public boundary](../dialogue/session.py) rejects secret markers and identifiers before converting clearly denominated hypothetical amounts to short scale groups. The [call plan](../control/conversation.py) puts checked public answers before verification. It resolves a gap using caller product evidence and the [local topic table](../dialogue/teams.py), and renders [spoken topics](../dialogue/spoken.py) separately from the closed audit labels. Neither provider can select a bank capability outside Control or authorize a confirmed operation.

## 07m · Call history, repeated items and savings interest

[Query history](../dialogue/queries.py) resolves every member before [material selection](../dialogue/material.py). The first query in a family may use published defaults. If that yields an answer, the history records its quoted offer separately from the caller's conditions. A follow-up can continue that offer but cannot introduce new defaults. If a reset or an earlier unanswered question leaves a material field open, code asks about it.

An explicit member reference selects the base. Otherwise even `new` inherits omitted and `missing` fields from the latest compatible family context. The projection records each inherited key and source reference. A stated value or `uncertain` supersedes that field. Age and category represent one condition. A literal caller span is required for a reset, e.g. `"reset":{"amount":"ignore the amount"}` or `"reset":{"*":"start over"}`. A different family has separate history. The bounded book retains the latest group for each family.

A comparison or independent fully restated requests can leave several choices. Code compares the stated fields against the choices and asks one question naming the alternatives if the best matches would inherit different terms. It never uses the resulting price to break a tie. The writer can select a specific member on the next turn.

Use one ordered alternative per different amount, term or locker option. A writer can repeat one identical item with `"quantity":[{"identical":3},"three times"]`. A bare count above one on the wire triggers validation failure. A single priced total with no count also fails validation. The existing retry receives the invalid field name and a reminder about evidence. No extra attempt is added. Counts above one must be local to their operand in a comparison. Code selects every member before releasing a comparison or total.

[Savings calculations](../dialogue/incremental.py) use the full hypothetical balance and a named schedule. The `savings` family supports `portion`, `rate` and `total`. Both rate queries walk the contiguous published bands, reporting each positive portion and annual rate. The domestic schedule is explicitly scoped to Ivy. Unsupported totals, unknown schedules, missing balances and balances requiring a branch quote offer Accounts & Deposits. The offer remains open for consent. The minimum-balance cells on the same source pages remain on the ordinary evidence path.

See [07m evidence and limits](reports/07m-inherit.md).

## 07l applicability, questions and transport

[Material selection](../dialogue/material.py) first restricts the approved table by the confirmed fields in each structured member. It checks minimum deposits and exclusions before considering any default. On the first query only, for unstated FD dimensions it narrows the offer to domestic, regular and callable when those columns exist. An age selects the published category. A specified foreign currency selects the FCNR family. The defaults describe what is quoted and remain outside caller evidence. Explicit uncertainty cannot silently select a default.

If compatible rows agree on the unit and price, the [executor](../dialogue/query_executor.py) reads back the qualifying terms and counts their common value once in arithmetic. Where published prices still differ, the [question](../dialogue/query_questions.py) uses a distinguishing dimension and the available options. An unresolved member holds back the comparison. An alternative senior or non-callable uplift is calculated only from eligible published peers, with both sources attached.

Before accepting a completion the [writer](../dialogue/cache_writer.py) checks nested queries against a temporary copy of the [call state](../dialogue/queries.py). A malformed attempt cannot consume a reference. Business conflicts such as incompatible age and category require clarification. A transport failure, empty completion or invalid query can consume the remaining attempt as in 07k. Luna low compact remains primary and Ember compact is the configured fallback. The eight-second live deadline includes retrieval and reserves up to 2.8 seconds for Ember. No new attempt follows publication. The comparison writer still disables cross-provider fallback and recovery. See [evidence and limitations](reports/07l-material-clarify.md).

## 07k public financial queries

The [compact live writer](../app/live.py) and [evaluation writer](../scripts/benchmark/compare_writers.py) use [structured queries](../dialogue/queries.py) for ordinary domestic, NRE, NRO and FCNR deposit tariffs, NEFT, RTGS and IMPS fees and annual locker rents. Set `BV_STRUCTURED_QUERIES=0` at startup to roll back. This changes the public writer contract. No bank capability, customer data, confirmation or verification lives in this language.

The normal call still sends one JSON request to Luna low. Both providers see the same schema, redacted public exchange and a bounded projection of typed queries. The [wire adapter](../dialogue/cache_writer.py) removes migrated price cells from the evidence. Other public parts retain the existing directory or prose contract. The model supplies the caller's exact words for each new field. No caller condition parser runs to construct the query or to select, check or correct its row. The legacy frame is deferred to the other parts after planning. Retrieval can rank sections using the question and public history. The query executor always has the full approved table.

For example, a request to compare inward and outward RTGS charges can produce this public query.

```json
{
  "family": "transfer",
  "operation": "compare",
  "fact": "difference",
  "shared": {"channel": ["rtgs", "RTGS"]},
  "alternatives": [
    {"fields": {"direction": ["inward", "receive"]}},
    {"fields": {"direction": ["outward", "send"]}}
  ]
}
```

- Each field has a typed value and literal evidence span, or `missing` or `uncertain`. Omission denotes missing information. Fields, categories, products and supported operations are closed. The [pinned table](../kb/rate_table.py) supplies the vocabularies. A span check establishes that the words occurred. Their interpretation still depends on the writer.
- `new` introduces a request subject to the 07m inheritance rules. `compare` preserves caller order. `revise` changes values. `retain` and `return_to_previous` can select earlier members. A top-level or alternative-level `ref` such as `transfer_1.2` selects the second member. A bare ID works only for a single member. `retain` lists copied fields or uses `["*"]` to copy all unchanged fields. Up to 12 typed queries, including partial clarifications, are available in this call. A stale, foreign or ambiguous reference cannot select a price.
- Durations use integer day, month or year units. Code combines base and increment before converting whole years to 365 days and remaining months to 30 days under the publication convention. An `add` expression can adjust a referenced amount or term. Age uses the published senior threshold. Contradictions and uncertain material dimensions get one question.
- The [executor](../dialogue/query_executor.py) checks deposit minima, inclusive slab bounds and column applicability. Where confirmed fields already rule out every row, it reports publication absence. It withholds all prices in an ambiguous comparison. Code renders the row, conditions, unit and period, multiplies quantities, and computes totals, extrema and percentage-point or rupee differences. It never computes maturity proceeds. Only checked speech reaches the opening callback. Control retains the existing authority for personal work and actions.

See [validation and deviations](reports/07k-structured-query.md).

## Historical 07j condition evidence and call flow

[CallState](../dialogue/call_state.py) records the public turn that set each condition, its confidence and any retained or relative reference. The [operation](../dialogue/operations.py) carries the same evidence to each comparison member. Uncertain values stay out of the compact request and tariff filters. A material uncertainty asks for one distinction before any price is released. [Number roles](../dialogue/number_roles.py) keep quoted charges, counts, rates, ages and terms separate from a new principal. The duration key still uses the 07i publication convention.

The [binder](../dialogue/bound.py) accepts compatible proposals and resolves conflicts from the published options for each member. A simultaneous change to slab and column is one decision. When the caller asks for a standard offer, the answer states its basis. Publication absence uses the actual caller conditions and the minimum deposit rule. Decisions are recorded before combining repeated sentences. [Validation replay](../scripts/benchmark/correctness_replay.py) compares these checks with the actual text delivered by Control.

A [collapsed gap](../dialogue/recovery.py) returns to independent caller spans. A visible, uniquely applicable tariff can answer a public span. A mixed opening that needs a public prose answer can spend its single recovery on those public spans within the original deadline. Only Control resolves a private request. The agenda keeps the pending gaps through verification and asks the caller to select a team if several remain. See [07j results and limitations](reports/07j-trust-row.md).

## Underlying 07i live answer path

The live [cascade](../app/live.py) uses GPT-6 Luna low with [compact evidence](../kb/compact.py). Set `BV_KB_DSN` to the approved public pgvector index or publish that index in `DATABASE_URL`. A stale or absent index leaves the question open. Rules-only rehearsals still work offline. Earlier whole-publication modes remain available to controlled comparison and fixture runners.

[Operations](../dialogue/operations.py) split shared conditions from ordered comparison members. A member's position survives a correction, even when two members use one cell. The [binder](../dialogue/bound.py) checks each alternative against the dated publication. It can replace a conflicting cell with a unique applicable tariff, request a distinguishing condition or report a proven exclusion. The [calculator](../dialogue/calculation.py) keeps counts separate from source identifiers. [Assembly](../dialogue/probe.py) checks spoken members and conclusions before calling the speech callback.

The [writer](../dialogue/cache_writer.py) reserves cold input, maximum output and potential OpenAI cache writes. The shared live deadline includes retrieval. A transport or malformed-response failure can use one remaining attempt on Muse Ember 1.1 compact. A malformed response with no Meta credential can use Luna again. An already published answer prevents fallback. Direct human requests and urgent cases stay with Control.

Only an identified missing public fact can trigger [semantic recovery](../dialogue/recovery.py). A single query embedding complements full text on unseen approved passages. A retry can supply only that public part. A failed recovery cannot authorize a transfer. There is no whole-publication retry. See [07i results and scope](reports/07i-correctness.md).

## Historical 07h comparison and FIX1

[Control](../control/conversation.py) checks proposed handoffs against local
[capabilities](../control/capabilities.py) and the selected holding before
ordering the agenda. A recognized operation returns through the normal verification,
ownership and confirmation checks. A cancellation invalidates the change while
preserving the subject. A transfer uses the caller's product family and issue.
Only a durable receipt ends the call. The [agenda](../control/agenda.py) records
one closed outcome per recognized part, including failures with reasons.

The [comparison](reports/07h-compare.md) selects a writer and either the pinned
whole publication or [compact sections](../kb/compact.py) from the public hybrid
index. Both share the renderer, checks and controller. The examples are separate
from each mode's immutable first message. All OpenAI KB requests use the same
24h retention option and rolling receipt monitor. Comparison runs disable vendor
fallback. The existing live route is unchanged.

## Historical 07g speech path

[Control](../control/conversation.py) owns the call. Its [call state](../dialogue/call_state.py) holds the public history, normalized public conditions, comparison partners, question agenda and deferred gaps. A new turn replaces explicitly changed conditions. Each multipart span can refine that frame. Only the bounded public exchanges and condition projection reach the writer. Neither the agenda nor keypad values, protected results, card labels or confirmation bindings are serialized into prompts. An unrelated product starts a new frame.

The [whole-KB prompt](../dialogue/probe.py) includes a deterministic directory built from the 460 rows of the reviewed publication, followed by the original approved passages. Each cell is addressed as its passage ID and local ordinal joined by a colon. The [planner](../dialogue/planner.py) proposes one or more cell IDs, descriptive evidence, closed read or action names, a clarification or explicit unsupported parts. The writer has no tools. Sol is primary and Ember is the transport fallback. A checker mismatch uses no model call.

[Cache identity](../dialogue/prompt_cache.py) applies to the entire public directory and KB in a dedicated first system message. All stage and turn data follows. The versioned key is shared by every KB chat path. The service records per-request and rolling token ratios for OpenAI KB usage receipts, warning below 60% over ten receipts. This monitor never routes calls. Historical retrieval descriptions below predate the [shared publication change](reports/07g-binding.md#cache-follow-up--offline-only).

The [binder](../dialogue/bound.py) resolves a proposed ID, checks the product, attribute and applicable caller dimensions and keeps the selected cell when compatible. Only an explicit current contradiction with one compatible alternative permits a substitution. An inherited disagreement is recorded and cannot authorize a substitution. Ambiguity can supply the options for a single question. Values, units, slab boundaries, exception text and periodicity come from the publication. A rate at a published tenure boundary is explicitly distinguished from an out-of-range term. Decimal arithmetic covers compatible differences and sums, specified per-item charges and supported percentage charges with floors or ceilings. No interest accrual or EMI estimate is inferred. The full source list accompanies the result.

For prose the quote must match the approved passage. A financial cell outside the table or a restriction in the source uses extractive wording, including qualifiers outside a shortened quote. Other descriptions retain local-language wording with safety and nonfinancial quantity checks. This is a conservative trade-off. Some Hindi and Hinglish replies contain English source wording. The checks do not prove the writer chose the best evidence.

The [spoken row contract](../dialogue/row_speech.py) lets the writer arrange the product, attribute and value in a sentence. Code fills all three slots, including financial qualifiers. Missing or unsafe wording uses a localized sentence. Reconciliation runs across the whole reply, combining genuine exceptions, discarding repeats and withholding prices when the same published tariff conflicts with itself. See [Fix 2](reports/07g-binding.md#fix-2--current-conditions-and-spoken-answers).

Public speech is assembled before playback. Checked read proposals pass through the existing SIMULATED verification and ownership controls. A card write additionally requires its own live confirmation binding. A pending clarification or processing failure keeps a writer gap on hold across keypad steps. A writer-declared gap can transfer after other work finishes. Several destinations prompt for a choice. Human requests have a separate route. Only a durable receipt marks a transfer complete. See the [07g report](reports/07g-binding.md) for measured coverage, exceptions and limitations.

## Historical 07f planner

07f sends redacted caller requests and non-data agent context to one [planner](../dialogue/planner.py). It uses the approved corpus and latest public conditions. Public claims need quotes. Personal and action proposals use closed names. Only Control can authorise the bank operation. No verification value, bank result or confirmation target is added to planner history. The [call plan](../control/conversation.py) returns public speech, drains held reads after verification and waits for a separate bound confirmation before any write. It transfers one outstanding team directly or asks for a choice. Only a durable receipt closes the call.

[Quantity checks](../dialogue/quantities.py) account for caller conditions. A unique matching tariff row can trigger a correction. A single batch correction has at most three seconds within a 6.8-second writer deadline. See the [report](reports/07f-flow-precision.md).

The [follow-up gate](../dialogue/routing.py) keeps ambiguous public references open. Only the whole-KB writer can mark a public gap for transfer. Failed checks or requests yield a clarification. Confirmed human requests and Control outcomes have separate paths. Corrections see only the allowed passages. The shared ledger releases failed reservations while preserving any settled usage. Provider diagnostics store status and error codes without response bodies.

## Historical D-075 writer

D-075 supersedes the historical routing and rendering designs below. [The probe](../dialogue/probe.py) serializes all approved passages in source order, including prices. The JSON contract carries the caller question, status, claims and clarification for each part, plus a top-level reply. A claim contains one passage ID, quote and spoken sentence. The unchecked top-level reply never goes to speech. The caller language and instruction to omit unsolicited effective dates follow the stable prefix. The [writer](../dialogue/cache_writer.py) sends alternating public caller and assistant messages from this call. It attempts GPT-6.2 Sol low, then Muse Ember 1.1 low on failure or an unavailable reservation. The normal app deadline is eight seconds per writer request including fallback. The whole-KB path is independent of the historical retrieval token threshold and frozen menu.

1. Resolve the ID against the approved publication and require a contiguous quote, allowing whitespace, quotation marks, rupee notation and grouping separators.
2. Compare spoken quantities with quote quantities. Retain effective-date metadata on the citations.
3. Use the cited cell to identify candidate product and attribute rows. Normalize the public conditions with [slots](../dialogue/tariffs.py) and compare prices against matching [published values](../data/kb/rate_table.json). A changed condition can point the correction to a different cell.
4. Apply the [published age threshold](../dialogue/conditions.py) to deposit rates. Batch table and senior mismatches into one correction with the allowed rows. Preserve the initial successful claims. Only the failed positions can be repaired. A persistent mismatch leaves a gap.

The checker releases the surviving sentences together after the correction decision. The [call plan](../control/conversation.py) separates protected clauses from the public turn and executes only caller-derived requests. It delivers public sentences first, holds the remaining work across keypad verification, then resumes with the call's proof. A card change still requires its own bound confirmation. One team gets a single offer. Several teams get a choice. The [adapter](../control/local.py) accepts a positive answer to a pending offer, an explicit team choice or the accept control. Rejection clears the offer. A fresh question starts another plan. Only a queue receipt closes the AI conversation. The summary uses closed topic labels.

## Historical D-074 prices and conditions

D-074 supersedes the historical sheet and claim descriptions below. In the integrated product planner the model receives a value-free catalogue for tariff lookups, plus non-tariff passages for ordinary product questions. It identifies a product, variant, attribute and caller conditions. It cannot authorize a read or a change. [Streaming parsing](../dialogue/cache_writer.py) removes generated answers from table parts. The same final and preview checks refuse tariff passages and money or percentage claims on the free-text path. Frozen tariff menu responses cannot bypass the product planner. Personal balances and card controls remain in Control.

[Compilation](../scripts/compile_rate_table.py) pins the approved KB digest, derives conditions from source cells and headers, and emits the [JSON](../data/kb/rate_table.json), [review CSV](../data/kb/rate_table.csv) and [coverage and conflicts](../bench/results-07d/coverage.md). To republish, run `uv run --frozen python scripts/compile_rate_table.py`, inspect the CSV and conflicts, update the reviewed table digest in [selection](../kb/rate_table.py), and run the publication and lookup tests. A digest mismatch prevents selection. A source match proves provenance, not human sign-off on every interpretation.

[Normalization](../kb/rate_slots.py) uses the same units as the compiler. The comparison key assigns 365 days to each full year and 30 to residual months, retaining explicit extra days. It is a deterministic demonstration convention, with no calendar start date. Earlier public conditions remain call-local. A current age takes precedence over stale category labels. A single matched row supplies the display value, applicability and citations. Multiple matches prompt for a differentiating condition. Conflicts and misses get a localized offer. [Rendering](../dialogue/tariffs.py) uses code to compute differences for compatible simple amounts or percentages. No interest accrual, repayment calculation or unstated waiver is inferred.

## Historical D-071 design and evidence

### Why two tiers

On the same 60 validation questions, the orchestrator used GPT-5.5 to judge both paths. Its [reported aggregates](../bench/results-07c/d065/comparison.json) led to the cache-first decision.

| Path | Fully correct | Remaining outcomes | Reported time |
|---|---:|---|---:|
| Retrieval at `d506bd4` | 28/60 | 24 declines, 1 wrong fact, 7 unspecified | 3.2 s |
| Whole-KB probe | 37/60 | 22 partial, 1 transfer, 0 wrong facts | 1.7 s |

These are historical prototype results. D-066 returns the cache tier to one call after the owner observed excessive declines and slow correction attempts with D-065. The [ten-question smoke](../bench/results-07c/d066/smoke.json) measures text latency only. Independent accuracy scoring belongs to the orchestrator.

## Publication

The [router](../dialogue/generation.py) reads `KB_CACHE_TOKENS` (default 80,000). Its publication table pins the measured count to the approved file SHA-256. For this 2,408-passage corpus, joining `kb.chunks.line(p)` with newlines in JSONL order gives 64,176 tokens using o200k_base. Instructions, schema, caller and completion are additional. Remeasure that exact serialization when publishing a changed corpus. Over-budget and unmeasured approved versions use retrieval. A file that fails approval cannot enter either writer.

### Retrieval index

1. The [index job](../scripts/index_kb.py) checks the approved SHA-256 of [passages.jsonl](../data/kb/passages.jsonl). Each source paragraph or table row keeps its evidence ID. [Chunk construction](../kb/chunks.py) prepends the complete section path, including inherited table headings. The first heading identifies the product family. PostgreSQL retains the source document, path, position, effective date when supplied and KB hash.
2. The job batches up to 128 headings and passages per request to text-embedding-3-small at 512 dimensions. The embedding input filter removes sensitive markers. The [public table](../db/kb.sql) has a cosine HNSW index and an English tsvector with a GIN index. It uses the same PostgreSQL 16 database as the app. No customer fields enter the index.
3. An advisory transaction lock serializes builders. A complete matching hash skips embedding. A changed approved corpus replaces the rows in one transaction. A failed build rolls back. Readers filter on their pinned hash, so a release with an unmatched index can still answer from the core but cannot use stale chunks. See the [runbook](DEPLOY.md) for rollout.

## One caller turn

- The adapter redacts input and enforces keypad, cancellation, ownership, dispute and readback rules. A verified exact menu hit can reuse in-memory audio. Fixed journeys and deterministic reads can bypass the model. The local fake-speech harness keeps its offline templates.

### Cache tier

The owner selected GPT-6.2 Sol and Meta Ember from the [orchestrator’s measurements](../bench/results-07c/d071/orchestrator.json). The probes used low reasoning, a cached whole corpus, independent judging and manual review. A dash means no measurement supplied. These results describe the probes before integration. The previous integrated revision at `5f7a7ba` had 31 fully correct answers and three wrong answers on 60 sealed singles.

| Validation writer | Fully correct | Wrong facts | p50 / p95 / max (s) |
|---|---:|---:|---|
| gpt-6.2-sol | 59/60 | 0 | 4.3 / 6.6 / 7.2 |
| gpt-6.1-terra | 58/60 | — | — |
| gpt-5.4-mini | 37/60 | — | — |

The hard multi-turn probe included 45 conversations with 181 turns, of which 173 were scored. It covered follow-ups, changed conditions, corrections and cross-turn comparisons. Remaining gaps included incomplete answers and two empty Ember replies.

| Writer | Fully correct | Wrong facts | p50 / p95 / max (s) | Approx. USD/turn |
|---|---:|---:|---|---:|
| gpt-6.2-sol | 155/173 | 0 | 4.1 / 5.4 / 8.8 | 0.0093 |
| muse-ember-1.1 | 153/173 | 0 | 4.2 / 5.8 / 8.5 | 0.0004 |
| gpt-6.1-terra | 80% | — | — | — |

The [cache writer](../dialogue/cache_writer.py) makes one streaming JSON-object chat completion in the normal case. Both endpoints receive the same system instructions and stable `[id] section > section :: text` prefix. OpenAI's cache key hashes the KB version and complete system prefix. Up to eight recent public exchanges follow as user and assistant messages, then the current product question and language. The latest caller condition wins. Only checked public text and local clarifications enter this call-local history. Personal read requests stay in Control. Keypad events, bank results, masked labels and account context have no history slot. The writer receives no tools. The full proposed reply is ignored.

Each request starts with OpenAI `gpt-6.2-sol`. A transport failure, fast timeout or HTTP error including 429 switches to `muse-ember-1.1` at `https://api.meta.ai/v1`. Both use low reasoning. Empty or malformed answer JSON gets one same-provider retry before failover. The wall deadline of eight seconds covers both providers and retries. After audio has been committed, a broken stream takes the safe handoff path to avoid replaying contradictory speech. Diagnostics include provider, model, attempt, status and timing. Budget reservations assume cold input. Usage settles in integer nanodollars, with uncertain charges left reserved. The SIMULATED hosted ledger limits both providers together.

The [stream checker](../dialogue/generation.py) accepts complete claim objects. A possible competing number or waiver waits until the parts array closes so the checker can resolve conflicts before playback. [Live playback](../app/live.py) queues checked lines in order, uses verified audio when available, cuts waiting audio on first PCM and suppresses stale generations on interruption. The adapter retains the final source list, cursor, verification and queue operations. It speaks only the remaining text after streamed claims. Exhaustion goes to the mapped team. The [smoke](../bench/results-07c/d071/smoke.json) measures checked text availability, excluding synthesis and playback.

### Retrieval tier

- The [planner](../dialogue/generation.py) uses GPT-5.4 mini with a stable system message containing instructions, team ownership, product and section titles and every rate-sheet row under its headers. The caller language and bounded context follow in a separate message. For each public part the model proposes a list of catalogue IDs and an English search query in `conditions`. Each of the 565 non-sheet sections uses its first approved passage ID as an anchor, stable within the pinned corpus. Product overviews have anchors too. A catalogue title alone cannot support speech.
- For missing public evidence or a rejected rate-sheet proposal, [PostgreSQL](../kb/postgres.py) joins the approved anchors to every row with the same document, full section path and hash in source order. Code compares IDs and content with the approved section before prioritizing it. Unknown anchors get no priority. A failed sheet proposal can use the same search and second completion as any other public part. One embedding batch serves all requested searches. Each [search](../kb/postgres.py) takes up to 48 hits per index and adds reciprocal ranks with offset 60. A failed embedding request can still use full text. The packer interleaves the selected sections across questions first, then the complementary hybrid rankings. It expands each hit to every passage sharing its document and full path, and includes each parent once. It uses the pinned local source for the exact text. Groups that would exceed 12,000 UTF-8 bytes are skipped intact. This conservative bound limits byte-pair tokens in the evidence before JSON framing. The rate sheet already occupies the stable core.
- One additional structured completion handles all retrieved parts together. It can only fill those public slots.

### Checks and conversation

The cache tier retains the caller-span, language and safety boundaries. It speaks only individual claim text. The [cache evidence checks](../dialogue/cache_checks.py) apply to each claim independently.

1. The quote must be contiguous in the cited passage. Only whitespace, quote marks, rupee notation and thousands separators may vary. Case and other punctuation remain significant.
2. Spoken quantities, rupee amounts, percentages and dates must occur in that quote after normalization. Formatting can differ, including digit script, grouping commas and equivalent decimal precision. A bare number cannot establish a rupee or percentage amount.
3. For a quoted list with named categories, bind the value to the category the caller specified. For example, Savings Royale carries ₹499 and Royale Salary carries No Fee. The [list parser](../dialogue/binding.py) handles value-first exceptions, shared waivers and label-first prices.
4. For an age of 60 or above or an explicit senior request, require the senior value when quoted. In FD rows, the passage header identifies the applicable column.
5. Group competing values for the same item. Keep a unique match to the requested product or variant and discard unresolved conflicts. Check inward/outward, credit/debit, domestic/NRE/NRO, callable/non-callable and regular/senior against the quote, heading and named cells. Preserve separate alternatives in comparisons.
6. Render FD bands from the approved row. Retain literal prose ranges and reject changed endpoints or operators. The prompt requests exact values first, then frequency, category, currency, tax, decisive limits, waivers and exceptions. Colloquial readings must remain quote-supported. Code supplies the effective date from approved citation metadata.
7. For comparisons the writer proposes a separate difference between adjacent values. Code requires two surviving, independently quoted amounts or percentages of the same kind, checks the absolute difference with decimal arithmetic and renders both operands and the result. An invalid delta loses only that sentence. No earnings or EMI calculator runs here.

A failed claim drops out. Surviving claims keep their citations. If none survive, the missing part goes to the mapped team. Clarifications use localized prompts. Neither tier issues a correction call. The retrieval tier retains its [visible evidence and condition checks](../dialogue/evidence.py) and its planned search and answer stages.

Other legacy checks such as attribute, polarity and GST coverage remain diagnostic. The completeness instructions cannot guarantee that every condition will be mentioned. The checks cannot prove semantic correctness. A quote can omit an exception, a label may be unfamiliar, and a genuine figure can describe the wrong attribute. The writer cannot authorize a read or change.

- The [call plan](../control/conversation.py) preserves original part numbers and speaks public answers first. [Holding rules](../dialogue/holdings.py) distinguish an existing record from prospective terms, prices or eligibility. A possessive alone cannot authorize a read. The per-call queue retains the active typed request and ordered remaining parts across verification attempts, without keypad values. On success Control checks each read separately with the same live proof. Cancellation and lockout discard pending work. The queue lives in memory until call teardown. No recovery across process restart is implied. Card changes still need a bound keypad confirmation. No personal result, signature or keypad event goes to the writer. Last-four labels remain inside the trusted read path. Subsequent channel questions can reuse the verified call and fetch current switch values.
- A missing qualifier gets one localized question. For a transfer, code checks the proposed team against explicit topic cues and the product family of approved anchors. One unresolved team gets a SIMULATED transfer naming that team and its closed-label topics. Several teams trigger one choice. Topic or team wording selects a destination, with General as the fallback on an unresolved tie. The adapter reports receipt only after queue acknowledgement. See [team routing](../dialogue/teams.py) and [ordering tests](../tests/test_conversation.py).

## Operational limits

The application still holds the approved source and section map in memory. The cache threshold applies to public corpus tokens only. The retrieval pack has its own bound. The catalogue grows with the number of titles. A larger deployment should measure catalogue growth, concurrent database sessions, approximate-index recall and response latency on representative traffic. The [evaluation](EVALUATION.md) covers a synthetic text smoke and historical audio trials.
