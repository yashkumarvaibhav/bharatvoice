# 07n · Evidence and semantic validation

## Progress

Started on task/07n-semantic at bca4f1e. All banking operations are SIMULATED. Live provider runs used synthetic text only.
The [offline receipts](../../bench/results-07n/) distinguish the frozen 60-call writer oracle from the two historical validation replays. The latter predate structured queries. They test agenda safety and compatibility, not new generation quality. Each replay validates every agenda, checks for premature closure, pre-verification reads and card writes, and checks structural R7.

| Stage | Change | Offline gate | Paid measurement |
|---|---|---|---|
| [1](../../bench/results-07n/1.json) | Complete numerical spans, age recovery and signed offsets. Caller percentages cannot price an offer. Executor fixtures now supply literal numerical evidence. | 40 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [2](../../bench/results-07n/2.json) | Lossless public ₹ spans, ordered AMOUNT references, proposed fees, changes, comparisons and repeats. Literal compatibility inputs also require full coverage. No public_currencies port. | 51 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [3](../../bench/results-07n/3.json) | Independently check stated categories against the published age threshold. Require one clarification on conflict. | 60 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [4](../../bench/results-07n/4.json) | Separate stated, inherited, inferred, uncertain and offered conditions. Recompute offers after confirmed fields. Preserve non-domestic terms and read back conditions. | 70 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [5](../../bench/results-07n/5.json) | Request nonce and KB-scoped F and P handles. Reject incompatible cells. Restore exact whole lakh/crore formatting. | 73 counterexamples, 78/78 fixed, 97/97 each mode | 65/78 exact, 12 unnecessary questions, zero wrong prices |
| [6](../../bench/results-07n/6.json) | Shared deadline, reserve up to 4.2 s, JSON objects with local validation and allowlisted errors | 83 counterexamples, 78/78 fixed, 97/97 each mode | Ember 1/1 exact, zero unnecessary questions or wrong prices |
| [7a](../../bench/results-07n/7a.json) | Port 735b2f7. One sentence for two or three compatible choices on a single axis. | 83 semantic + 13 option tests, fixed and replay unchanged | Measured together at 7d |
| [7b](../../bench/results-07n/7b.json) | Port 69756f4. Localize checked statements and keep team summaries out of spoken transfers. | 83 semantic + 20 imported tests, fixed and replay unchanged | Measured together at 7d |
| [7c](../../bench/results-07n/7c.json) | Port cc1402a. One repair with closed diagnostics and condition checks. Normalize redundant reference pairs. | 83 semantic + 25 candidate tests, fixed and replay unchanged | Measured together at 7d |
| [7d](../../bench/results-07n/7d.json) | Port public-first behavior from b02e084. Require a disposition for public parts and play checked answers before verification. | 83 semantic + 31 candidate tests, fixed and replay unchanged | 40/43 exact, 3 unnecessary questions, zero wrong prices |

## Stage checks

[Commit and replay comparison](../../bench/results-07n/stages.json) gives the exact source revision and differences in recorded outcome metadata for every stage. It excludes reply wording. Each stage passed 2,379 executor checks over 117 rows, 496 omissions, 6,879 boundary checks, 8/8 synthetic probes and 8/8 reviewer checks. No false rejections among 147 positive controls, all 72 negatives corrected or withheld. Two pilot singles had no proposals. Both modes passed 97/97 eligible calls with 308 agenda snapshots each and zero premature closures. Each stage also passed 78/78 fixed final replies, with all six required clarifications and no extra questions or incorrect prices. No paid result is attributed to individual changes between checkpoints.


Stages 1–4 each produced 116 answer turns in both historical modes. Stage 5 produced 113. Four old whole-KB proposals no longer passed the compact directory check in each mode. Three prior answers became questions. The fourth was already a question. This is a cost of enforcing current-request scope. Product fallback attempts increased from 31 to 35. Both modes still refused 68 retired price proposals. Preset retries now have a separate retry reason, since a same-provider retry is not a fallback.

CI caught two regressions on stages 2–4 outside the focused gates. Preserving every grouped amount verbatim broke the legacy whole-lakh representation and a rules-only FD exclusion at three crore. Stage 5 uses exact integral lakh or crore forms only for their multiples. Other approved grouped prices remain intact. Both failing tests passed again. The structured planner also accepts old literal pairs with full occurrence validation, and exact old evidence IDs only when present in the current directory with the right type. Retired price claims can only produce a clarification.

## Stage 5 checkpoint and fallback

Tag 07n-stage5 is ee964346abaf93a4b1c4f2608de3a4d29030c99f, [CI 49935961451](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49935961451). The [first Luna low run](../../bench/results-07n/luna5.json) used 60 frozen synthetic calls and 97 writer attempts. There were 65 exact turns, 12 unnecessary questions and one question about the wrong field. All 60 answers matched. The 31 invalid attempts included 29 amount rejections, one reference and one tenure. No raw completions were saved, so this does not distinguish malformed roles from incomplete spans. Text latency was 2,172/5,848 ms p50/p95. USD 0.080591395 settled plus USD 0.0043955 reserved for a timeout. With USD 0.065013105 left, the second pass is restricted to odd-numbered calls, 10 whole calls per family and 43 turns, selected by position after seeing the first-pass results. Its projection uses the full first-pass cost per turn with 30% margin.

Both [Meta](https://dev.meta.ai/docs/structured-output) and [OpenAI](https://developers.openai.com/api/docs/guides/structured-outputs) document a ten-level limit. The tested routes send JSON-object mode only, with no schema or tool definitions. The prior 400 cause is unproven. The [07h historical compact summaries](../../bench/results-07n/historical-ember.json) show writer-turn p95 of 3.31 and 4.18 s, longer than the old 2.8 s reserve. These are proxies, not traces of the four timeouts. The new split reserves up to 4.2 s, at most 53% of the remaining budget. This can cut off slow primaries sooner when fallback is enabled.

The [live Ember smoke](../../bench/results-07n/ember.json) used a mocked primary consuming its whole allocation, then a real Meta request through product_writer and SIMULATED Control. The very first fallback matched the checked answer and citation set, with one opening. Zero HTTP 400, timeout or invalid Meta replies. Available 3,791 ms, provider 3,188 ms, remaining 622 ms, total text step 7,420 ms. The shared writer deadline starts inside the text step. USD 0.00072919. No further Meta calls.

The [first 7c experiment](../../bench/results-07n/7c-experiment.json) added an early literal quote check. Both modes lost one answer and product attempted an extra fallback. Removed this duplicate check and kept the existing grounded claim verification. The retained repair rechecks missing rows after inheritance only. Fully explicit publication gaps stay valid outcomes. A changed repair cannot add a callable condition over a retained non-callable deposit. The retry stays within the original two-attempt limit.

## Paired decision

Retain bf02e501351bc797d0001416b2c0a44d0cb75d8b, [runtime CI 49937874889](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49937874889). All 1,148 local Python tests passed. The [paired comparison](../../bench/results-07n/paired.json) uses the same 30 calls at both points. These are development results with a shared rendering oracle. They cannot establish a new sealed score, measure individual contributions of the four changes, or certify D-060.

| Run | Exact turns | Complete calls | Answers | Necessary questions asked correctly | Unnecessary / wrong field | Wrong prices | Text p50 / p95 (ms) |
|---|---|---|---|---|---|---|---|
| [Stage 5 full](../../bench/results-07n/luna5.json) | 65/78 | 48/60 | 60 | 5/6 | 12 / 1 | 0 | 2,172 / 5,848 |
| Stage 5 paired | 35/43 | 23/30 | 33 | 2/3 | 7 / 1 | 0 | 2,234 / 5,834 |
| [Stage 7 paired](../../bench/results-07n/luna7.json) | 40/43 | 27/30 | 37 | 3/3 | 3 / 0 | 0 | 1,890 / 4,628 |

Six turns improved, 36 held and one regressed. All mismatches were questions. The three remaining misses were relative amount changes in synthetic calls 13, 21 and 23, turn 2. The first two failed amount validation twice. The third, the sole regression, failed amount validation and then direction validation. Each withheld a price. The fixed writer passed all three. The stored field labels cannot establish a more specific cause. On the paired calls the number of amount rejections fell from 16 to five. The final run used 49 attempts, nine invalid, with all 37 answer openings exact. No further inference.

[Ledger reconciliation](../../bench/results-07n/spend.json) covers 146 OpenAI attempts, including retries, USD 0.123613865 settled plus at most USD 0.004395500 unreceipted. The upper bound is USD 0.128009365 of USD 0.15. One Meta request settled at USD 0.000729190 of USD 0.05. No dashboard reconciliation. The second Luna run used USD 0.043022470.

## Scope and limitations

The checkpoint is tagged and the four behavior ports are separate commits. The original 07m branch was left at b02e084. No strict provider schema, whole-prompt import, second currency rewriter, synthetic private identifiers, or changes to bank permissions. The parser covers the tested vocabulary and expression forms. Unsupported forms and uncertain references can still lead to clarification. Fresh results exercise the 60 frozen calls and their systematic half sample. The extra counterexamples are offline. No inference was run on private evaluation questions.

## Reproduction

Use Python 3.12, the frozen dependencies, an isolated PostgreSQL 16 database with pgvector in `DATABASE_URL`, and the approved local index in `BV_KB_DSN`. Each table row links to a receipt from that stage. In a private directory, save stdout of the following commands under the indicated names. The summary publishes only counts.

```sh
export CI=true
d=$(mktemp -d)
python -m scripts.benchmark.query_edges > "$d/executor"
python -m scripts.benchmark.material_edges > "$d/omission"
python -m scripts.benchmark.rate_edges > "$d/boundaries"
python -B ../logs/eval-checks/07h-synthetic-probes.py > "$d/probes"
python -B ../logs/eval-checks/reviewer-false-acceptance.py > "$d/reviewer"
python -c 'import json;from scripts.benchmark.binding_suite import fixtures,measure;print(json.dumps(measure(fixtures())))' > "$d/binding"
python -m scripts.benchmark.query_replay > "$d/replay"
python -m scripts.benchmark.query_fresh > "$d/fixed"
python -m scripts.benchmark.semantic_gate "$d"
```

The fixed writer checks the expected query against the synthetic fixture's independent tariff values, exclusions, totals and missing fields, then compares text, citations, query fields and opening. The two replay modes use the permitted 07h recordings, mock missing completions as timeouts and do not create embeddings. Counters refer to the cumulative pytest cases in test_semantic.py. They include multiple assertions per case.

Paid runs used opt-in `query_fresh --paid --semantic stage5`, `query_fresh --paid --semantic stage7` and `ember_smoke --paid` outside CI. No embeddings, AWS, speech, deployment, grading or sealed inputs. Costs are token-ledger estimates with unresolved attempts reserved at their upper bound. Latency measures the text step through Control. Connected voice latency was outside this run.

07n DONE bf02e501351bc797d0001416b2c0a44d0cb75d8b CI 49937874889
