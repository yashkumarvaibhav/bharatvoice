# 07n · Evidence and semantic validation

## Progress

Started on task/07n-semantic at bca4f1e. All bank operations and calls are SIMULATED.
The [offline receipts](../../bench/results-07n/) distinguish the frozen 60-call writer oracle from the two historical validation replays. The latter predate structured queries. They test agenda safety and compatibility, not new generation quality. Each replay validates every agenda, checks for premature closure, pre-verification reads and card writes, and checks structural R7.

| Stage | Change | Offline gate | Paid measurement |
|---|---|---|---|
| [1](../../bench/results-07n/1.json) | Complete numerical spans, age recovery and signed offsets. Caller percentages cannot price an offer. Executor fixtures now supply literal numerical evidence. | 40 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [2](../../bench/results-07n/2.json) | Lossless public ₹ spans, ordered AMOUNT references, proposed fees, changes, comparisons and repeats. Literal compatibility inputs also require full coverage. No public_currencies port. | 51 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [3](../../bench/results-07n/3.json) | Independently check stated categories against the published age threshold. Require one clarification on conflict. | 60 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [4](../../bench/results-07n/4.json) | Separate stated, inherited, inferred, uncertain and offered conditions. Recompute offers after confirmed fields. Preserve non-domestic terms and read back conditions. | 70 counterexamples, 78/78 fixed, 97/97 each mode | Deferred |
| [5](../../bench/results-07n/5.json) | Request nonce and KB-scoped F and P handles. Reject incompatible cells. Restore exact whole lakh/crore formatting. | 73 counterexamples, 78/78 fixed, 97/97 each mode | 65/78 exact, 12 unnecessary questions, zero wrong prices |
| [6](../../bench/results-07n/6.json) | Shared deadline, reserve up to 4.2 s, JSON objects with local validation and allowlisted errors | 83 counterexamples, 78/78 fixed, 97/97 each mode | Ember 1/1 exact, zero unnecessary questions or wrong prices |
| [7a](../../bench/results-07n/7a.json) | Port 735b2f7. One sentence for two or three compatible choices on a single axis. | 83 semantic + 13 option tests, fixed and replay unchanged | Paired pass after selection |
| [7b](../../bench/results-07n/7b.json) | Port 69756f4. Localize checked statements and keep team summaries out of spoken transfers. | 83 semantic + 20 imported tests, fixed and replay unchanged | Paired pass after selection |
| [7c](../../bench/results-07n/7c.json) | Port cc1402a. One repair with closed diagnostics and condition checks. Normalize redundant reference pairs. | 83 semantic + 25 candidate tests, fixed and replay unchanged | Paired pass after selection |
| [7d](../../bench/results-07n/7d.json) | Port public-first behavior from b02e084. Require a disposition for public parts and play checked answers before verification. | 83 semantic + 31 candidate tests, fixed and replay unchanged | Paired pass after selection |

## Stage checks

Stages 1–4 each produced 116 answer turns in both historical modes. Stage 5 produced 113. Four old whole-KB proposals no longer passed the compact directory check in each mode. Three prior answers became questions. The fourth was already a question. This is a cost of enforcing current-request scope. Product fallback attempts increased from 31 to 35. Both modes still refused 68 retired price proposals. Preset retries now have a separate retry reason, since a same-provider retry is not a fallback.

CI caught two regressions on stages 2–4 outside the focused gates. Preserving every grouped amount verbatim broke the legacy whole-lakh representation and a rules-only FD exclusion at three crore. Stage 5 uses exact integral lakh or crore forms only for their multiples. Other approved grouped prices remain intact. Both failing tests passed again. The structured planner also accepts old literal pairs with full occurrence validation, and exact old evidence IDs only when present in the current directory with the right type. Retired price claims can only produce a clarification.

## Stage 5 checkpoint and fallback

Tag 07n-stage5 is ee964346abaf93a4b1c4f2608de3a4d29030c99f, [CI 49935961451](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49935961451). The [first Luna low run](../../bench/results-07n/luna5.json) used 60 frozen synthetic calls and 97 writer attempts. There were 65 exact turns, 12 unnecessary questions and one question about the wrong field. All 60 answers matched. The 31 invalid attempts included 29 amount rejections, one reference and one tenure. No raw completions were saved, so this does not distinguish malformed roles from incomplete spans. Text latency was 2,172/5,848 ms p50/p95. USD 0.080591395 settled plus USD 0.0043955 reserved for a timeout. With USD 0.065013105 left, the second pass is restricted to odd-numbered calls, 10 whole calls per family and 43 turns, selected without consulting individual outcomes. Its projection uses the full first-pass cost per turn with 30% margin.

Both [Meta](https://dev.meta.ai/docs/structured-output) and [OpenAI](https://developers.openai.com/api/docs/guides/structured-outputs) document a ten-level limit. The tested routes send JSON-object mode only, with no schema or tool definitions. The prior 400 cause is unproven. The [07h historical compact summaries](../../bench/results-07n/historical-ember.json) show writer-turn p95 of 3.31 and 4.18 s, longer than the old 2.8 s reserve. These are proxies, not traces of the four timeouts. The new split reserves up to 4.2 s, at most 53% of the remaining budget. This can cut off slow primaries sooner when fallback is enabled.

The [live Ember smoke](../../bench/results-07n/ember.json) used a mocked primary consuming its whole allocation, then a real Meta request through product_writer and SIMULATED Control. The very first fallback matched the checked answer and citation set, with one opening. Zero HTTP 400, timeout or invalid Meta replies. Available 3,791 ms, provider 3,188 ms, remaining 622 ms, total text step 7,420 ms. The shared writer deadline starts inside the text step. USD 0.00072919. No further Meta calls.

The [first 7c experiment](../../bench/results-07n/7c-experiment.json) added an early literal quote check. Both modes lost one answer and product attempted an extra fallback. Removed this duplicate check and kept the existing grounded claim verification. The retained repair rechecks missing rows after inheritance only. Fully explicit publication gaps stay valid outcomes. A changed repair cannot add a callable condition over a retained non-callable deposit. The retry stays within the original two-attempt limit.
