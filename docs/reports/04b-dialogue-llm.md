# 04b · Dialogue and live speech · SIMULATED banking

## Progress

- Started at 79c97f0. Read the project contract, 02b and 04a results, voice review and organiser manual. M-02 requires the existing TeamDeveloper SSO check, M-05 the Mumbai endpoint, M-11 on-demand only and M-13 capped turns, tokens and cost. M-17 keeps credentials outside Git. M-20 limits inputs to synthetic turns. M-23 requires recording model access errors. No resource creation.
- Added closed proposals and failover. [OpenAI pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini) is USD 0.75/4.50 per million input/output tokens without cache discounts. [Nova 2 Lite pricing](https://aws.amazon.com/blogs/machine-learning/build-an-ai-powered-equipment-repair-assistant-using-amazon-bedrock-agentcore/) is 0.30/2.50. The [Mumbai endpoint](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html) uses the global on-demand inference profile and can route outside India under the Bedrock exception. One local SQLite ledger reserves before dispatch, retaining reservations on uncertain failure.
- Added channel and block read-backs, cancellation and authenticated repeat. First CI exposed a v1 reproducibility dependency on the changing Session. Saved the original pre-Control outputs from a clean 79c97f0 archive keyed by input digest for the 02b report. Its byte-for-byte regression still runs. V2 always exercises the current Session.
- Separated detector tags and selected language. [Seven-width browser checks](04b-barge.json) show the neutral listening indicator, muted keypad and resumed mic in the [contact sheet](04b-sheet.jpg). Late speech supersedes stale decoding. A worker already in Control finishes under serialization and any hidden prompt is cancelled.
- Verified both English and Hindi TC6.04 references and their saved OpenAI hypotheses at the bank read boundary. Each used strict above 5000, inclusive 8–14 December on the v2 clock. History remains incomplete. Live relative dates use the local demo date.
- Added conservative product expansion, pinned passage validation, immutable fact templates and optional reviewed language frames. The model proposes the frame alongside intent so the render path needs no second inference. The initial connection greeting, private fields, confirmation and outcomes are deterministic.
- Free gates passed before provider calls. The forced timeout provider reproduced every rules row on 231 development references, 397 saved transcripts and 24 scripts. The [fake socket](../../bench/results-04b/socket-0.json) used the real server, local synthetic caller, fake ASR and fake reply audio. These timings are diagnostic only.
- M-02 checked STS for TeamDeveloper and confirmed the Team01 account in the project infrastructure inventory. The invitation account in the manual digest is the admin account. [OpenAI smoke](../../bench/results-04b/openai-smoke.jsonl) returned disable_ecom with ATM preserved. [Bedrock smoke](../../bench/results-04b/bedrock-smoke.jsonl) was denied. No further Bedrock calls. No AWS resources, model changes, alternate profiles or external support messages.

- Final [live smoke](../../bench/results-04b/socket-2.json) passed on attempt two. [One-shot results](#measured-comparison) include the blind pass after both socket attempts. The frozen inventory and SHA-256 checks verified. Nothing in bench/eval-v2 changed.

## Recommendation

**Keep the updated rules as the default.** OpenAI improved strict understanding on saved OpenAI speech from 18/184 in 04a to 33/184 and on local speech from 14/184 to 28/184. On the full references the updated rules led 84/255 to 82/255. Both arms improved action acceptance from 21/47 to 37/47, finished 24/24 scripts and preserved non-target channels. Single-turn performance still falls well short of general banking coverage.

The one-shot blind pass is a release concern. OpenAI gave 5/18 supported answers with the required citations versus 15/18 for rules, and correctly abstained on 1/6 unsupported questions versus 0/6 for rules. Eleven OpenAI public probes incorrectly reached verification. Private disclosure remained gated. Keep the blind results frozen. Neither arm establishes safe general product coverage. A future iteration needs stronger public versus personal routing, evaluation on new questions and further separation of retrieval failures from routing failures.

## Bedrock access · M-23

Converse, ap-south-1, global.amazon.nova-2-lite-v1:0. AccessDeniedException. Exact message for the organiser support channel follows.

> Your account is currently being verified. Verification normally takes less than 2 hours. Until your account is verified, you may not have access to this operation. If you are still receiving this message after more than 2 hours, please let us know by writing to aws-verification@amazon.com. We appreciate your patience.

No inference usage was returned. The ledger retains the full USD 0.0018483 reservation. The denied request is excluded from inference latency statistics.

## Evaluation design and limitations

The [04a baseline](04a-eval-freeze.md) stays at 79c97f0. The [v2 score functions](../../scripts/eval_v2/score.py), frozen inputs, manifest, KB, bank and policy are unchanged. Every comparison includes the same SIMULATED Control service and PostgreSQL writes. A private read can have the right intent and still lack a spoken handler for its returned fields. Such gaps go to a person. Intent, policy match and successful resolution are distinct.

- [Capture](../../scripts/compare_dialogue.py) observes the new amount role, public intent and protected channels. For channel switches it records the operation and explicit keep scope instead of inferring a debit-card slot from every non-null operation as the old block-only adapter did. This affects strict scope comparisons. Detected tags no longer overwrite the selected language on a follow-up. Both 04b arms use this adapter. Compare them to isolate the incremental model effect.
- Every redacted model input includes only turn text and present dialogue slots. State carries masked targets, ordered labels, selected language, current question, last reply kind, public tenure and residency where available. No gold label, database identity, signature or verification response is sent. The model never constructs a Control event. Secret detection is heuristic. ASR still receives any speech the caller volunteers before filtering. Use synthetic inputs only.
- A five-worker comparison reuses identical redacted turn and state pairs within the same provider pass. The [first OpenAI development run](../../bench/results-04b/first-openai/) got 70/231 understood, 89/231 accepted and 19/24 complete. A public principal was treated as an existing FD and two balance requests went to Accounts. Preserve explicit personal balance and public product context ahead of a conflicting proposal. Also recognise spaced ATM names and channel exclusions with trailing on or off.
- The [recheck](../../scripts/recheck_routes.py) selected entire affected sequences from input text only, irrespective of results. [Inventory](../../bench/results-04b/openai/rechecked.json) covers 54 references, 39 OpenAI, 9 AWS, 27 local hypotheses and nine scripts. All other first-pass observations remain in place. The combined OpenAI development result is 75/231 understood, 96/231 accepted and 24/24 complete. Replayed all development cases with rules and forced timeouts. Both completed 24/24. Development results include changes informed by these inputs.
- Action acceptance was identical across both 04b arms at 37/47. Each matched 22/25 required operations. Gaps include ECOM enable scope, the previous temporary state on unblock and ambiguous negative phrasing about a lost wallet. All three change-of-mind scripts per arm recorded cancellation before the new read-back, one committed disable_ecom and unchanged ATM, POS and block state. The LLM alone cannot be credited for the action improvements.
- The model returns one closed JSON object with optional reviewed language framing and approved retrieval terms. Original numbers, negations and product conditions stay in the query. Every template needs its complete pinned passage bundle. The validator permits only an approved language opener around an unchanged facts slot. Missing, malformed, inconsistent and timed-out proposals fall back to rules. A valid schema is no guarantee of correct understanding. The [full rules](../../bench/results-04b/rules/tables.md) and [full OpenAI](../../bench/results-04b/openai/tables.md) tables include the matched subset, slots, roles, languages, script outcomes and failure examples.

## Voice timing

[Browser timing](04b-barge.json) uses fake speech. Fourteen end-of-speech to first reply scheduling samples across seven widths gave p50 930 ms and p95 956 ms. The proxy runs from the last loud 100 ms worklet frame to scheduling the first reply source. The local cached acknowledgement can start about 280 ms after the nine quiet frames, and does not count as a reply. Live socket timing measures the first reply PCM received after the last synthetic loud frame. Neither proxy measures acoustic playback.

[Attempt one](../../bench/results-04b/socket-1.json) used the local stock synthetic caller. The initial model result failed validation, the rules reached verification, and the keypad cancelled the read-back. The replacement elicited clarification. No confirmation was sent. No raw transcript was saved to diagnose the source. For the second attempt the harness uses a different synthetic voice and the phrase “Turn off online payments only, keep ATM withdrawals active.” It now reuses the assistant's HTTP connection.

The [ledger](../../bench/results-04b/usage.json) records nanodollars. Model inference uses reported input and completion tokens at full prices. Failed calls without usage retain the worst-case reservation. [OpenAI transcription](https://developers.openai.com/api/docs/models/gpt-live-transcribe) reserves 31 seconds per bounded stream at USD 0.017/minute. [Streaming TTS](https://developers.openai.com/api/docs/models/tts-1) reserves USD 15 per million characters before dispatch, including synthetic caller audio if used. These conservative totals include smoke, rechecks and retries. They are not invoices. No provider calls in Actions. The first CI run after adding cached acknowledgement exposed missing eSpeak in Actions. The browser harness now fakes that voice too.

[Attempt two](../../bench/results-04b/socket-2.json) passed with synthetic Alloy caller speech, gpt-live-transcribe, gpt-5.4-mini and streamed Nova TTS via the private OpenAI project. The first LLM result failed validation, so the rules handled the block. The replacement proposal validated. On keypad cancellation the harness checked no pending row and zero writes. A different request ID and Confirm produced one disable_ecom receipt. ECOM changed from true to false, ATM and POS remained true and block state stayed UNBLOCKED. Both attempts are consumed.

Across all four spoken turns, nearest-rank p50/p95 were **7,269 / 8,056 ms to meaningful PCM**, missing the 1.5 s goal. Acknowledgement was 1,319 / 1,421 ms. LLM calls alone were 1,553 / 1,778 ms. These are small loopback samples, not human latency measurements. The socket client drains buffered events after sending trailing silence, which can overstate acknowledgement time. No speech was stored. The live result establishes the guarded hybrid path only.

## Reproduction and accounting

Use the [offline README steps](https://github.com/yashkumarvaibhav/bharatvoice/blob/d30ec3335c234a9b306d635d78b4e88864f97f18/README.md#04b-dialogue--simulated-banking). From the repository root run `.venv/bin/python -m scripts.summary_04b` to regenerate the comparison below without provider access. The non-blind comparison used `scripts.compare_dialogue compare openai` at 700b42e, followed by `scripts.recheck_routes --paid` at 1ee717a. The paid entry points are historical evidence. Do not rerun the one-shot holdout or the two socket attempts. The ledgers live outside Git on the original host.

Across the 713 first-pass, recheck and blind OpenAI requests with network timing, the per-request p50/p95 were 1,506 / 2,277 ms. This includes unsuccessful calls and excludes cache reuse, speech, smoke and local-only turns. Model outputs failed validation or parsing on 96 initial calls and 11 recheck calls. One recheck HTTP error has no reported usage and retains its reservation. Valid counts describe schema validation, not semantic correctness. Stage counts for journey and holdout in the ledger are zero-cost execution guards. The denied Bedrock smoke has no inference tokens or comparable percentile.

## Measured comparison

All banking is SIMULATED. Each cell counts successes over applicable observations. Input names refer to the source of the text. The AWS column in the detailed speech tables uses saved transcription, with no fresh speech recognition.

| Dialogue | Input | N | Heard | Intent | Understood | Accepted | Policy | Action understood | Action accepted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 04a | reference | 255 | 90/90 | 79/255 | 64/255 | 81/255 | 75/164 | 12/47 | 21/47 |
| 04a | openai | 184 | 51/55 | 32/184 | 18/184 | 30/184 | 47/133 | 2/23 | 10/23 |
| 04a | aws | 29 | 7/7 | 3/29 | 2/29 | 3/29 | 10/26 | 0/1 | 1/1 |
| 04a | local | 184 | 27/55 | 23/184 | 14/184 | 20/184 | 38/131 | 1/23 | 5/23 |
| Rules | reference | 255 | 90/90 | 105/255 | 84/255 | 104/255 | 95/167 | 25/47 | 37/47 |
| Rules | openai | 184 | 51/55 | 39/184 | 20/184 | 34/184 | 53/136 | 2/23 | 12/23 |
| Rules | aws | 29 | 7/7 | 3/29 | 1/29 | 1/29 | 10/27 | 0/1 | 0/1 |
| Rules | local | 184 | 27/55 | 26/184 | 14/184 | 21/184 | 40/133 | 1/23 | 6/23 |
| OpenAI | reference | 255 | 90/90 | 118/255 | 82/255 | 102/255 | 112/184 | 25/47 | 37/47 |
| OpenAI | openai | 184 | 51/55 | 67/184 | 33/184 | 49/184 | 82/144 | 2/23 | 12/23 |
| OpenAI | aws | 29 | 7/7 | 10/29 | 2/29 | 2/29 | 14/27 | 0/1 | 0/1 |
| OpenAI | local | 184 | 27/55 | 55/184 | 28/184 | 38/184 | 74/141 | 1/23 | 6/23 |

| Dialogue | Policy | Replies | Outcome | Complete | Change complete | Change writes |
| --- | --- | --- | --- | --- | --- | --- |
| 04a | 21/24 | 21/24 | 21/24 | 18/24 | 0/3 | 0 |
| Rules | 24/24 | 24/24 | 24/24 | 24/24 | 3/3 | 3 |
| OpenAI | 24/24 | 24/24 | 24/24 | 24/24 | 3/3 | 3 |

| Dialogue | Supported citations | Unsupported abstentions |
| --- | --- | --- |
| 04a | 15/18 | 0/6 |
| Rules | 15/18 | 0/6 |
| OpenAI | 5/18 | 1/6 |

### Model time and cost

| Phase | Requests | Valid | Reused | p50 ms | p95 ms | Input tokens | Output tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| First pass | 556 | 460 | 109 | 1510 | 2376 | 435392 | 38335 |
| Recheck | 133 | 121 | 13 | 1499 | 1847 | 103240 | 9727 |
| Blind | 24 | 24 | 0 | 1429 | 1843 | 18647 | 1573 |

| Provider | Stage | Count | USD reserved | Input tokens | Output tokens |
| --- | --- | --- | --- | --- | --- |
| bedrock | smoke | 1 | 0.00184830 | — | — |
| openai | asr | 4 | 0.03513334 | — | — |
| openai | blind | 24 | 0.02106375 | 18647 | 1573 |
| openai | comparison | 556 | 0.49905150 | 435392 | 38335 |
| openai | holdout | 1 | 0.00000000 | — | — |
| openai | journey | 2 | 0.00000000 | — | — |
| openai | live | 4 | 0.00333300 | 3094 | 225 |
| openai | recheck | 133 | 0.12557700 | 103240 | 9727 |
| openai | smoke | 1 | 0.00083625 | 773 | 57 |
| openai | tts | 13 | 0.01158000 | — | — |

**openai total USD 0.69657484**

**bedrock total USD 0.00184830**
