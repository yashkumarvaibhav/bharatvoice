# BharatVoice public answers · D-066

All banking, identity verification, card changes, audit events and queues are SIMULATED. The public product corpus is independent of the customer workbook.

## Why two tiers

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

The [writer](../dialogue/writer.py) sends a stable system prefix with one `[id] section > section :: text` line per passage. The prompt cache key hashes the pinned version, instructions including the corpus, and schema. The caller, prior public context and requested language follow in a separate message. One structured GPT-5.4 mini completion proposes public, personal, action or unavailable parts in caller order, with language and quoted public claims. The model must respect stated conditions, ask one short question for a missing distinction that affects the answer, and return `not_in_kb` for each unsupported part. The cache schema omits retrieval fields and free-form reply text. Cache hits depend on the provider. Budget admission assumes cold input. Diagnostics record the tier and digest, and Control records a `kb_version` audit event for cited model-path replies. The separate exact-response audio cache still uses the frozen reviewed menu.

### Retrieval tier

- The [planner](../dialogue/generation.py) uses GPT-5.4 mini with a stable system message containing instructions, team ownership, product and section titles and every rate-sheet row under its headers. The caller language and bounded context follow in a separate message. For each public part the model proposes a list of catalogue IDs and an English search query in `conditions`. Each of the 565 non-sheet sections uses its first approved passage ID as an anchor, stable within the pinned corpus. Product overviews have anchors too. A catalogue title alone cannot support speech.
- For missing public evidence or a rejected rate-sheet proposal, [PostgreSQL](../kb/postgres.py) joins the approved anchors to every row with the same document, full section path and hash in source order. Code compares IDs and content with the approved section before prioritizing it. Unknown anchors get no priority. A failed sheet proposal can use the same search and second completion as any other public part. One embedding batch serves all requested searches. Each [search](../kb/postgres.py) takes up to 48 hits per index and adds reciprocal ranks with offset 60. A failed embedding request can still use full text. The packer interleaves the selected sections across questions first, then the complementary hybrid rankings. It expands each hit to every passage sharing its document and full path, and includes each parent once. It uses the pinned local source for the exact text. Groups that would exceed 12,000 UTF-8 bytes are skipped intact. This conservative bound limits byte-pair tokens in the evidence before JSON framing. The rate sheet already occupies the stable core.
- One additional structured completion handles all retrieved parts together. It can only fill those public slots.

### Checks and conversation

The cache tier retains the caller-span, language and safety boundaries. It speaks only individual claim text. The [cache evidence checks](../dialogue/cache_checks.py) apply to each claim independently.

1. The quote must be a nonempty literal substring of the cited approved passage.
2. Spoken quantities, rupee amounts, percentages and dates must occur in that quote after normalization. Formatting can differ, including digit script, grouping commas and equivalent decimal precision. A bare number cannot establish a rupee or percentage amount.
3. For a quoted list with named categories, bind the value to the category the caller specified. For example, Savings Royale carries ₹499 and Royale Salary carries No Fee. The [list parser](../dialogue/binding.py) handles value-first exceptions, shared waivers and label-first prices.
4. For an age of 60 or above or an explicit senior request, require the senior value when quoted. In FD rows, the passage header identifies the senior column.

A failed claim drops out. Surviving claims keep their citations. If none survive, the missing part goes to the mapped team. Clarifications use localized prompts. Neither tier issues a correction call. The retrieval tier retains its [visible evidence and condition checks](../dialogue/evidence.py) and its planned search and answer stages.

On the cache tier, legacy checks such as attribute, tenure, amount band, residency, callability, polarity, GST and comparison coverage produce diagnostic reason labels only. The checks cannot prove semantic correctness. A quote can omit an exception, a label may be unfamiliar, and a genuine figure can describe the wrong attribute. The writer cannot authorize a read or change.

- The [call plan](../control/conversation.py) preserves original part numbers and speaks public answers first. [Holding rules](../dialogue/holdings.py) distinguish an existing record from prospective terms, prices or eligibility. A possessive alone cannot authorize a read. The per-call queue retains the active typed request and ordered remaining parts across verification attempts, without keypad values. On success Control checks each read separately with the same live proof. Cancellation and lockout discard pending work. The queue lives in memory until call teardown. No recovery across process restart is implied. Card changes still need a bound keypad confirmation. No personal result, signature or keypad event goes to the writer. Last-four labels remain inside the trusted read path. Subsequent channel questions can reuse the verified call and fetch current switch values.
- A missing qualifier gets one localized question. For a transfer, code checks the proposed team against explicit topic cues and the product family of approved anchors. One unresolved team gets a SIMULATED transfer naming that team and its closed-label topics. Several teams trigger one choice. Topic or team wording selects a destination, with General as the fallback on an unresolved tie. The adapter reports receipt only after queue acknowledgement. See [team routing](../dialogue/teams.py) and [ordering tests](../tests/test_conversation.py).

## Operational limits

The application still holds the approved source and section map in memory. The cache threshold applies to public corpus tokens only. The retrieval pack has its own bound. The catalogue grows with the number of titles. A larger deployment should measure catalogue growth, concurrent database sessions, approximate-index recall and response latency on representative traffic. The [evaluation](EVALUATION.md) covers a synthetic text smoke and historical audio trials.
