# 04c · Speech latency and routing · SIMULATED banking

## Progress

- Started on 952530a. Read 04b, its audit, the spec, traceability and AWS manual. M-02 requires TeamDeveloper via aureka SSO before inference. M-05 uses Mumbai, M-11 on demand only, M-13 one capped smoke, M-17 local demo credential only, M-20 synthetic data, M-23 record access errors. No resource creation.
- Added payload-free per-generation milestones and a delayed [socket replay](../../scripts/profile_04c.py). The client reads while sending. No external services used for profiling.

## Baseline design

The two 04b socket files record total and LLM times only. The fake replays their four LLM waits, the [02b](../../bench/results/openai.jsonl) median final lag (909 ms), an assumed 1.25 s setup overlapping speech and a stress envelope of 1.05–2.4 s additional ASR lag and 2.4 s TTS. This split is synthetic, calibrated to reproduce the aggregate. It cannot identify which upstream service dominated 04b. The real handler processes 100 ms frames and waits for nine quiet frames before committing. Only then can ASR finish, the model propose, Control decide and TTS start. The old client also waited for all trailing silence before reading the socket. Compare drain_ms with ack_ms and first_ms. The latter is the first reply PCM received at loopback, excluding acknowledgements. The browser separately measures first playback scheduling. Neither measures speaker output.

[Delayed baseline](../../bench/results-04c/delayed-before.json) over four turns gave nearest-rank p50/p95 7,259/8,070 ms versus live 7,269/8,056 ms. Run the profile module at the first 04c commit to reproduce the old path.

- Added early commits on sustained speech with a pre-Control continuation guard, ordered sentence playback and a 1.6 s live inference deadline. Only the proposal runs in the deadline worker. A late result has no path to Session. A detached rules pass intercepts typed requests without contacting Control. Acknowledgement now waits for an unresolved turn at 1.1 s from last loud frame.
- [OpenAI transcription](https://developers.openai.com/api/docs/guides/realtime-transcription) uses manual commits and minimal delay. Commit at 300 ms after ten voiced frames or 500 ms after four. Short fragments, unfinished conjunctions and segmented Transcribe retain 900 ms. Speech resumed inside the guard supersedes the generation and replays its buffered prefix. The guard overlaps ASR and releases by 900 ms. Overlapping decodes use distinct connections. Only a completed, item-matched connection returns to the same call. Model and voice use keep-alive. The greeting warms five fixed, non-personal prompts in RAM, played only on exact template match. Other replies stream the first sentence, prefetching the remainder into a bounded queue. PCM conversion retains split samples instead of waiting for 4,800 bytes.

[After](../../bench/results-04c/delayed-after.json), same delays without a prompt cache, p50/p95 fell to 4,866/6,028 ms for four turns. The LLM was skipped on all four. A fake protocol test initially used an ordinary Bedrock dialogue stage. Updated the test to request the sole permitted smoke stage and verified the second reservation is refused.

## Evaluation protocol

The [free outage replay](../../bench/results-04c/offline.txt) matched rules row for row on 231 development references, 397 saved hypotheses and 24 journeys. [Runner](../../scripts/compare_04c.py) uses the unmodified frozen loader, 04b capture and evaluator v2. Rules use no model. LLM requests a proposal on eligible inputs. Cascade tries the detached typed request first, rejecting ambiguous targets, mixed scopes and weak balance cues. All arms retain the same Control gates. Inference is shared only on identical redacted input and state, including the recorded 1.6 s cutoff. For evaluation a slow request runs to completion for accounting but the late proposal is discarded. The paid comparison is deferred until the KB and schema changes land to avoid spending twice.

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
- Moved the slow-turn acknowledgement threshold to 1.5 s. Warmed first sentences of four reviewed public templates alongside static clarification and verification audio. The full cited answer must still match before using an exact opening. No private results or mutable read-backs are cached.
