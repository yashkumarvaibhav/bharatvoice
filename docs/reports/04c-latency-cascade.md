# 04c · Speech latency and routing · SIMULATED banking

## Progress

- Started on 952530a. Read 04b, its audit, the spec, traceability and AWS manual. M-02 requires TeamDeveloper via aureka SSO before inference. M-05 uses Mumbai, M-11 on demand only, M-13 one capped smoke, M-17 local demo credential only, M-20 synthetic data, M-23 record access errors. No resource creation.
- Added payload-free per-generation milestones and a delayed [socket replay](../../scripts/profile_04c.py). The client reads while sending. No external services used for profiling.

- Selected **cascade** for the OpenAI demo. It accepted 209/628 development observations, compared with 196 for model-first and 152 for rules. It matched rules on accepted actions (55/94), completed 24/24 journeys and made one verified SIMULATED change in the live replacement test.
- **Live p50 met the goal, p95 missed.** First meaningful PCM was 1,446/3,407 ms across all 19 turns versus 7,269/8,056 ms across four in 04b. See [socket iterations](#socket-iterations) for the changing mix, cached replies and separate final replay.
- The [ledger export](../../bench/results-04c/usage.json) retained USD 0.452538096 OpenAI and USD 0.001205 Bedrock. No paid calls remain in this step. The single Bedrock attempt was throttled.

## Baseline design

The two 04b socket files record total and LLM times only. The fake replays their four LLM waits, the [02b](../../bench/results/openai.jsonl) median final lag (909 ms), an assumed 1.25 s setup overlapping speech and a stress envelope of 1.05–2.4 s additional ASR lag and 2.4 s TTS. This split is synthetic, calibrated to reproduce the aggregate. It cannot identify which upstream service dominated 04b. The 04b handler processes 100 ms frames and waits for nine quiet frames before committing. Only then can ASR finish, the model propose, Control decide and TTS start. The old client also waited for all trailing silence before reading the socket. Compare drain_ms with ack_ms and first_ms. The latter is the first reply PCM received at loopback, excluding acknowledgements. The browser separately measures first playback scheduling. Neither measures speaker output.

[Delayed baseline](../../bench/results-04c/delayed-before.json) over four turns gave nearest-rank p50/p95 7,259/8,070 ms versus live 7,269/8,056 ms. Run the profile module at the first 04c commit to reproduce the old path.

- Added early commits on sustained speech with a pre-Control continuation guard, ordered sentence playback and a 1.6 s live inference deadline. Only the proposal runs in the deadline worker. A late result has no path to Session. A detached rules pass intercepts typed requests without contacting Control. The first iteration waited for an unresolved turn at 1.1 s from last loud frame.
- [OpenAI transcription](https://developers.openai.com/api/docs/guides/realtime-transcription) uses manual commits. Initially tested minimal delay, then selected low delay. Commit at 300 ms after ten voiced frames or 500 ms after four. Short fragments, unfinished conjunctions and segmented Transcribe retain 900 ms. Speech resumed inside the guard supersedes the generation and replays its buffered prefix. The guard overlaps ASR and releases by 900 ms. Overlapping decodes use distinct connections. Only a completed, item-matched connection returns to the same call. Model and voice use keep-alive. The greeting warms five fixed, non-personal prompts in RAM, played only on exact template match. Other replies stream the first sentence, prefetching the remainder into a bounded queue. PCM conversion retains split samples instead of waiting for 4,800 bytes.

[After](../../bench/results-04c/delayed-after.json), same delays without a prompt cache, p50/p95 fell to 4,866/6,028 ms for four turns. The LLM was skipped on all four. A fake protocol test initially used an ordinary Bedrock dialogue stage. Updated the test to request the sole permitted smoke stage and verified the second reservation is refused.

## Evaluation protocol

The [free outage replay](../../bench/results-04c/offline.txt) matched rules row for row on 231 development references, 397 saved hypotheses and 24 journeys. [Runner](../../scripts/compare_04c.py) uses the unmodified frozen loader, 04b capture and evaluator v2. Rules use no model. LLM requests a proposal on eligible inputs. Cascade tries the detached typed request first, rejecting ambiguous targets, mixed scopes and weak balance cues. All arms retain the same Control gates. Inference is shared only on identical redacted input and state, including the recorded 1.6 s cutoff. For evaluation a slow request runs to completion for accounting but the late proposal is discarded. The paid comparison followed the KB and schema changes to avoid spending twice.

## Public product routing

Product questions enter a separate lookup path before private handlers. It first checks unmodified constraints and reviewed passage bundles. An unsupported result may use a proposed approved search term, with citation validation repeated. Personal reads proposed on unclear inputs require independent evidence. [Regression](../../tests/test_llm.py) uses a deliberately wrong private FD proposal against development information turns and all saved variants. Existing personal account selection tests still pass. Only development inputs informed changes. A classifier cannot guarantee correct interpretation of arbitrary unseen or garbled speech.

## Closed provider format

04b already requested strict JSON but permitted incompatible field combinations. [Four-field schema](../../dialogue/llm.py) uses one route for a read, action, public expansion, transfer or other response, a constrained ending, protected channel set and bounded day count. Code expands this into the existing validated proposal. Amounts, dates, language and wording remain deterministic. The shorter instruction and 80-token cap replace 04b's 192-token cap. The provider can no longer generate arbitrary framing text or propose a read and write together. Protocol tests cover both providers, all routes and conflicting fields.

## Provider preflight

TeamDeveloper SSO verified with STS against the project inventory. One [Bedrock smoke](../../bench/results-04c/bedrock-smoke.jsonl) on global.amazon.nova-2-lite-v1:0 via ap-south-1 returned ThrottlingException. Exact M-23 message for Searce follows.

> Too many tokens per day, please wait before trying again.

No inference tokens returned. No retry, quota change, resource or external message. [Private OpenAI smoke](../../bench/results-04c/openai-smoke.jsonl) proposed disable_ecom with ATM protected. All step calls use one [SQLite ledger](../../dialogue/budget.py) with integer nanodollars. [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) costs USD 0.75/4.50 per million input/output tokens, without discounts. [ASR](https://developers.openai.com/api/docs/models/gpt-live-transcribe) reserves 31 seconds per stream at USD 0.017/minute. [TTS](https://developers.openai.com/api/docs/models/tts-1) reserves USD 15/million characters including Alloy caller, Nova replies and warmup. The ledger retains uncertain charges and caps ASR streams at 20. Totals are upper estimates, not invoices.

The [free socket](../../bench/results-04c/socket-fake.json) ran the full ten-turn sequence with one SIMULATED write. The [browser regression](04c-barge.json) uses simulated audio and measures first playback scheduling. No UI states changed.

## Default decision and rechecks

The first [three-way pass](../../bench/results-04c/) gave 146, 197 and 208 accepted over 628 observations for rules, model-first and cascade. Corresponding action counts were 55, 54 and 54 over 94. Cascade matched all 24 scripts and all three changes of mind. Model-first missed the Hinglish balance script, asking for clarification. A timeout on a clearly retracted target in development cost cascade one action. The [correction replay](../../scripts/recheck_04c.py) selected every explicit correction between two scoped endings, including the previously accepted ordering. Both [before and after rows](../../bench/results-04c/cascade/recheck.jsonl) are saved. The fast path requires exactly two distinct labels and the rules must select the second. Both observations now pass with no provider. No other input met that predicate. This brought cascade to 209/628 and 55/94 with no additional operation mismatches.

Cascade is the default in OpenAI speech mode. Local speech remains free by default. The re-used holdout ran after the routing changes and is excluded from selection. The result recovers the 04b rules citation count. Unsupported coverage remains a material gap. Three unsupported probes got an answer and three got clarification. None earned the required abstention. No further KB tuning on these questions.

## Socket iterations

- [First](../../bench/results-04c/socket-1.json) with minimal transcription delay, the opening block request elicited clarification and no write. The connection was ready 393 ms after speech ended. No transcript was retained to infer why. Kept this sample.
- [Second](../../bench/results-04c/socket-2.json) starts the connection during greeting, sets low delay with banking vocabulary and uses “Please put a temporary block on my debit card.” The same 04b replacement follows keypad verification and cancellation. The harness checks no pending row, zero writes before replacement, a fresh confirmation binding and one disable_ecom receipt. ATM and POS remained enabled and the card remained unblocked. Ten spoken turns including the separate eight-probe call gave 2,312/3,407 ms. Waiting on two unambiguous personal reads cost more than a second each. At 1.1 s acknowledgements even interrupted fast transitions.
- Added deterministic requests for both account balances and a single outstanding loan with conflict guards. [Rechecked](../../scripts/recheck_reads_04c.py) all 13 affected private inputs across all arms. [Earlier and current rows](../../bench/results-04c/read-recheck.jsonl) include the model-first recheck, including timeouts. Only these private cases changed. The proposal-attempt column below describes the initial pass before both rechecks. No holdout access during either recheck.
- Moved the slow-turn acknowledgement threshold to 1.5 s. Warmed first sentences of four reviewed public templates alongside static clarification and verification audio. Retrieval still validates the full citation bundle and playback requires an exact opening match. No private results or mutable read-backs are cached.

- [Final replay](../../bench/results-04c/socket-3.json) used the same eight follow-up probes from the second run. Their p50/p95 went from 2,312/3,407 to 1,221/2,360 ms. Six skipped model inference and got no acknowledgement. The two incomplete card turns used the model and received a clarification. All eight first sentences were RAM hits. The action pair was not repeated. This was a warm-path check after development on these probes.
- Checked the audio transport with two seconds of reported socket backlog across seven browser widths. The previous client silently skipped frames there. Now the socket queues them in order, failing the call on a full turn of backlog. Cancelling playback also closes the sentence generator and its prefetch task.

## Reading the measurements

All 19 synthetic English caller turns used the private OpenAI demo project over the real loopback WebSocket. All iterations and the unsuccessful first attempt count. The two earlier [04b attempts](04b-dialogue-llm.md#voice-timing) covered block and replacement only. Only the second 04c run completed that pair, at 1,255 and 2,506 ms. This is not a matched estimate of general caller latency. Of 19 replies, 17 began with cached audio and two required new synthesis. The slowest uncached response needed 2,030 ms for TTS alone. A verification request or focused clarification counts as meaningful, a waiting phrase does not.

Nearest-rank p50/p95 use the last loud 100 ms caller frame to first reply PCM (first_ms). The stricter first reply chunk over RMS 400 (signal_ms) was 1,469/3,407 ms. The browser uses fake audio to measure scheduling separately. No acoustic playback was measured. Stage intervals overlap and use applicable rows only. A cached opening has no network first byte. The 04b live captures lack separate ASR, Control, wording and synthesis spans, so no retrospective estimates are substituted.

One invalid OpenAI proposal out of 511 requests (0.20%) compares with 107/713 in 04b. The comparison alone had one failure out of 489. Reuse contributes no request. Validation is separate from semantic correctness and latency. Of the initial development requests, 25 exceeded the 1.6 s cutoff. Input groups overlap across engines. Info cited counts answers with evidence, while the re-used holdout requires the specified citations. Single-turn coverage remains limited even with the selected default.

Rebuild the tables without provider access using `.venv/bin/python -m scripts.summary_04c`. [Regression checks](../../tests/test_comparison_04c.py) reconcile tables, token totals, spend ceilings, action evidence and socket profiles. See the [offline setup](https://github.com/yashkumarvaibhav/bharatvoice/blob/094243f95013ae2ffda81632e108d696b5669626/README.md#04c-latency-and-dialogue--simulated-banking).

## Measured results

| Arm | Input | Understood | Accepted | Policy | Action understood | Action accepted | Info cited | Info verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rules | reference | 73/231 | 91/231 | 97/167 | 25/47 | 37/47 | 20/25 | 0 |
| rules | openai | 22/184 | 37/184 | 54/136 | 2/23 | 12/23 | 13/22 | 0 |
| rules | aws | 2/29 | 2/29 | 11/26 | 0/1 | 0/1 | 1/2 | 0 |
| rules | local | 15/184 | 22/184 | 40/133 | 1/23 | 6/23 | 7/22 | 0 |
| rules | all | 112/628 | 152/628 | 202/462 | 28/94 | 55/94 | 41/71 | 0 |
| llm | reference | 84/231 | 103/231 | 126/170 | 24/47 | 36/47 | 21/25 | 0 |
| llm | openai | 38/184 | 54/184 | 90/137 | 2/23 | 12/23 | 14/22 | 0 |
| llm | aws | 4/29 | 4/29 | 19/27 | 0/1 | 0/1 | 1/2 | 0 |
| llm | local | 27/184 | 35/184 | 64/135 | 1/23 | 6/23 | 11/22 | 0 |
| llm | all | 153/628 | 196/628 | 299/469 | 27/94 | 54/94 | 47/71 | 0 |
| cascade | reference | 92/231 | 111/231 | 134/170 | 25/47 | 37/47 | 21/25 | 0 |
| cascade | openai | 40/184 | 56/184 | 94/137 | 2/23 | 12/23 | 14/22 | 0 |
| cascade | aws | 4/29 | 4/29 | 19/27 | 0/1 | 0/1 | 1/2 | 0 |
| cascade | local | 30/184 | 38/184 | 68/135 | 1/23 | 6/23 | 11/22 | 0 |
| cascade | all | 166/628 | 209/628 | 315/469 | 28/94 | 55/94 | 47/71 | 0 |

| Arm | Complete | Outcome | Change complete | Change writes | Proposal attempts incl. reuse |
| --- | --- | --- | --- | --- | --- |
| rules | 24/24 | 24/24 | 3/3 | 3 | 0 |
| llm | 23/24 | 24/24 | 3/3 | 3 | 608 |
| cascade | 24/24 | 24/24 | 3/3 | 3 | 460 |

| Stage in ms | N | p50 | p95 |
| --- | --- | --- | --- |
| 04b first_ms | 4 | 7269 | 8056 |
| 04b ack_ms | 4 | 1319 | 1421 |
| 04c first_ms | 19 | 1446 | 3407 |
| 04c ack_ms | 13 | 1112 | 1543 |
| 04c signal_ms | 19 | 1469 | 3407 |
| 04b LLM | 4 | 1553 | 1778 |
| ASR setup or reuse, overlaps speech | 19 | 14.82 | 1914.46 |
| Silence to endpoint | 19 | 305.42 | 713.24 |
| Endpoint to sent commit | 19 | 1.15 | 102.11 |
| Commit to final | 19 | 898.16 | 1420.79 |
| Final to worker | 19 | 0.01 | 0.02 |
| Rules to typed request, fast path | 10 | 1.47 | 18.08 |
| LLM wait | 7 | 1289.59 | 1451.33 |
| Control | 12 | 2.6 | 12.05 |
| Decision to template | 12 | 0.02 | 0.07 |
| Final wording | 19 | 0.0 | 0.78 |
| All dialogue and Control | 19 | 30.95 | 1457.58 |
| TTS first byte on network | 2 | 1374.67 | 2029.79 |
| Cache to PCM | 17 | 0.01 | 0.02 |
| First PCM to socket send | 19 | 0.1 | 0.63 |
| Fake browser scheduling | 14 | 939 | 1030 |

Re-used holdout · 15/18 supported with required evidence, 0/6 correct unsupported abstentions and 0/24 routed to verification.

Private OpenAI proposal outcomes across smoke, development, re-used holdout and live, excluding reuse

| Status | Count |
| --- | --- |
| ValidationError | 1 |
| ok | 510 |

| Provider | Stage | Count | USD reserved | Input tokens | Output tokens |
| --- | --- | --- | --- | --- | --- |
| bedrock | smoke | 1 | 0.001205000 | — | — |
| openai | asr | 19 | 0.166883346 | — | — |
| openai | comparison | 489 | 0.237384000 | 253434 | 10513 |
| openai | holdout | 1 | 0.000000000 | — | — |
| openai | live | 7 | 0.003339750 | 3577 | 146 |
| openai | re-used holdout | 6 | 0.002885250 | 3079 | 128 |
| openai | read-pass | 1 | 0.000000000 | — | — |
| openai | read-recheck | 8 | 0.003831750 | 4113 | 166 |
| openai | smoke | 1 | 0.000489000 | 508 | 24 |
| openai | socket | 3 | 0.000000000 | — | — |
| openai | tts | 66 | 0.037725000 | — | — |

openai total USD 0.452538096

bedrock total USD 0.001205000
