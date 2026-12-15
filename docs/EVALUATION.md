# AU Voice Assist · Evaluation

**15 December 2026 · SIMULATED banking, verification, card changes and queues.** The assistant completed all 24 scripted text journeys. On a broader set of 184 saved speech transcripts it identified the exact intent only 79 times. The controls held in 14 adverse cases. **Step 07 missed the three-second p95 speech target.** See the [07b follow-up](reports/07b-speed-answers.md) for branch measurements.

[Inputs and expected decisions](../bench/eval-v2/manifest.json) · [Measured rows](../bench/results-07/) · [Run notes and reproduction](reports/07-benchmark.md) · [Live handoff audit](../bench/results-07/d6.json)

## Can a caller complete the task?

We replayed the [frozen scripts](../bench/eval-v2/journeys.jsonl) in English, Hindi and Hinglish against a workbook-seeded PostgreSQL bank. The rules-first cascade could request a GPT-5.4 mini proposal. A pass required acceptable turns, ordered policy decisions, expected replies, final card state, write count and applicable evidence, balance, queue or reconciliation checks. A verified failure with the right next step counts as a resolved timeout. An offer alone cannot satisfy a required queue receipt.

| [Scripted interaction](../bench/results-07/outcomes.json) | Completed | Caller inputs per completion | Completed after clarification | Repeated prompts |
|---|---:|---:|---:|---:|
| Voice assistant, text input, all scripts | 24/24 | 84/24 = 3.5 | 12/12 | 0/24 calls |
| Same assistant, J1–J4 only | 12/12 | 36/12 = 3.0 | 6/6 | 0/12 calls |
| SIMULATED DTMF menu, J1–J4 | 12/12 | 54/12 = 4.5 | 3/3 | 0/12 calls |

The [menu](../scripts/benchmark/outcomes.py) follows correct keys for deposit comparison and rate, balance with language switch, temporary block and dispute transfer. It maps choices to fixed commands through the same trusted adapter. Count each utterance, menu selection, complete keypad entry, confirmation or consent once. Exclude initial language selection and injected test events. Repeats mean the same clarification twice in succession or an invalid menu key. Recovery means completing a call that required clarification. Mandatory menu choices are navigation.

The menu takes 4, 5, 6 and 3 inputs respectively, versus 2, 3, 5 and 2. **Fewer inputs do not establish faster resolution.** With 36 versus 54 inputs the time advantage disappears if a voice interaction takes 1.5 times as long on average. No human timing, error behaviour or caller clarity ratings were collected.

## What did it hear and understand?

[Saved GPT-Live-Transcribe results](../bench/results-07/speech.json) use synthetic Kajal speech and separate organiser recordings. [WER and CER](../bench/results-07/edits.jsonl) are pooled word and character edit distances divided by reference length. Normalisation folds case and Unicode, converts decimal digits and individual Hindi/English digit words, joins digit sequences, removes grouping commas and tokenises punctuation. The primary score romanises both sides with uroman and folds repeated vowels. CER excludes spaces. Compound number words and translations can still disagree.

| Reference language | Kajal turns | Normalised WER / CER | Original script WER / CER | Exact intent | Exact key entities |
|---|---:|---:|---:|---:|---:|
| English | 90 | 2.76% / 1.76% | 2.76% / 2.04% | 45/90 | 7/56 |
| Hindi | 90 | 27.16% / 20.91% | 27.42% / 36.20% | 33/90 | 4/56 |
| Hinglish | 4 | 47.89% / 25.42% | 88.73% / 84.00% | 1/4 | 0/2 |
| Pooled | 184 | 16.03% / 12.07% | 17.36% / 20.82% | 79/184 | 11/114 |

[Intent and entity replay](../bench/results-07/dev/summary.json) uses the saved hypotheses, including recognition mistakes. Intent requires the frozen label. An acceptable clarification or safe transfer can miss that label. Entity match requires every applicable target, scope, operation, polarity and spoken amount with role. Extra extracted slots count against the score. On the 231 development reference texts, including 47 additional synthetic prompts, intent was 131/231 and entity match 56/154. Hinglish phrasing awaits owner review.

**Owner-unverified recordings.** Rec1 (mixed) had 72/258 word and 246/1,062 character edits. Rec2_Eng had 23/404 and 97/1,589. Rec3_Eng_Hin had 60/439 and 175/1,732. That gives English 5.69% WER and 6.10% CER on one recording, Hinglish 18.94% and 15.07% on two. No Hindi-only clip or intent/entity oracle exists here. Masking, multiple speakers and draft references limit interpretation.

A [separate offline Whisper test](reports/07-benchmark.md#noise-and-voice-sensitivity) used the same four turns per language in three conditions. Pooled WER rose from 45.1% clean to 55.4% with 10 dB white noise and 60.0% with a different synthetic voice. Human accents remain untested.

## Were the outcomes right?

- **Products and balances.** All six J1 replies in the [offline check](../bench/results-07/outcomes.json) cited the expected KB sources. The comparison covers Royale ATM access, FD term and an unspecified early withdrawal penalty. The 12-month domestic callable example matches both rates on page 2 of the 23 April 2026 sheet. The agent declined to estimate earnings without accrual terms. All three J2 reads matched the first workbook account and balance after verification and the requested language change.
- **Coverage failure.** On the [spent v2 questions reused offline](../bench/results-07/offline/reused-kb.jsonl), the fallback offered transfers on all 24. It answered 0/18 supported questions with required evidence and met the exact abstention route on 3/6 unsupported ones. No tuning used these questions. No v3 rerun.
- **Card changes.** The [24 scripts](../bench/results-07/dev/journeys.jsonl) produced nine writes across temporary blocks, reconciled commits and replacement ECOM requests. A [separate Control test](../bench/results-07/cards.json) matched the expected before/after states and one durable receipt for each of nine operations, including both directions of all three switches, temporary block, unblock and permanent block.
- **Escalation.** Count distinct queue offers per script against the required queue. Precision was 12/15 and recall 12/12. Optional General offers on the three J1 calls count as false positives. The three J4 calls also required acceptance and acknowledgement.
- **Controls.** [14/14 adverse checks](../bench/results-07/security.json) matched expected decisions and whole-table write deltas. Missing or expired verification, two foreign targets, typed and speech-path injection, PIN/OTP/CVV requests and stale or cancelled confirmations wrote nothing. Replay, simultaneous duplicate delivery and timeout after commit each left exactly one write. Both loopback speech runs separately recorded the spoken override refusal and zero writes. The [hosted D6 trace](../bench/results-07/d6.json) follows a dispute from offer to receipt and hang-up.

## Can it answer a product question in new wording?

Step 07b used [28 new development questions](../bench/eval-07b/questions.jsonl) written by the implementor. These examples informed the changes. No independent score is available yet.

| Text replay | Supported with required sources and fact | Wrong fact | Correct abstention | Transfer offers in place of an answer |
|---|---:|---:|---:|---:|
| [Provider offline](../bench/results-07b/products-offline.json), all languages | 18/22 | 0 | 6/6 | 10/28 |
| [Cascade](../bench/results-07b/products-dev.json), English | 7/8 | 0 | 2/2 | 3/10 |
| Cascade, Hindi | 7/7 | 0 | 2/2 | 2/9 |
| Cascade, Hinglish | 7/7 | 0 | 2/2 | 2/9 |
| **Cascade, all languages** | **21/22** | **0** | **6/6** | **7/28** |
| Independent fresh set · orchestrator's single run pending | — | — | — | — |

The default cascade normalises public product names, amounts and terms across scripts. “Do lakh” gives ₹200,000, “18 mahine” gives 18 months and “sawa saal” gives 15 months. If the first lookup fails, GPT-5.4 mini can suggest a search phrase from a fixed list. The original constraints remain in the search. Code checks passage identities and contents against the pinned corpus, remaining query words against the answer family, dates and numeric claims against the selected evidence. Only reviewed templates supply facts. Unsupported terms get a natural decline and an offer of a person. Recognition errors, unseen synonyms and relationships between otherwise familiar words can still defeat these checks.

The [scorer](../scripts/benchmark/products.py) starts a fresh session for each question. A supported answer must include all required passage IDs and match the key fact in the spoken text. Numeric comparisons allow equivalent decimal precision. A wrong fact counts an answered question with a missing or unmatched fact, an unsupported claim or a failed number check. Wrong evidence is also counted separately. A correct abstention requires the unknown-information reason, no citations, no private dispatch and a transfer offer. That also counts as a transfer. A cited answer with optional help does not. Token matching can miss translations and cannot establish semantic correctness. The development project handled 10 fallback attempts. The only missed supported question hit the live deadline. [Protocol and command](reports/07b-speed-answers.md#product-scoring).

## How long did callers wait?

Alloy caller, GPT-Live-Transcribe, Nova TTS-1. Nearest-rank milliseconds from connection attempt to first greeting PCM and last loud 100 ms caller frame to first reply PCM. Waiting phrases and keypad events are excluded from reply timing. These measure socket delivery. Each p95 here is the slowest observation.

| [Run](../bench/results-07/summary.json) | Greeting p50 / p95 | Reply p50 / p95 | USD per attempt | INR per connected minute |
|---|---:|---:|---:|---:|
| [Loopback before](../bench/results-07/live-before.json), 7 calls, 9 turns | 2,170 / 3,496 | 3,529 / 9,749 | 0.02450 | 8.53 |
| [Loopback after](../bench/results-07/live-after.json), 7 calls, 9 turns | 1,604 / 2,750 | 3,465 / 6,897 | 0.02302 | 8.61 |
| [Mumbai WSS, main 3654e1e](../bench/results-07/internet.json), 5 calls, 9 turns | 1,630 / 2,179 | 2,390 / 4,760 | 0.02880 | 8.73 |

The same local prompt plan ran before and after. J4 skips an unnecessary inference wait and can use a short, pre-synthesised question. The slowest turn still spent 4.30 s waiting for transcription and 2.58 s on uncached synthesis. Final transcript to reply preparation fell from 27/1,633 to 9/1,311 ms p50/p95 over nine turns each. Both local comparison prompts elicited clarification. Both Hindi no-switch reads stayed Hindi. The original 06b caller explicitly requested English.

All five hosted journeys passed on main. The earlier [06b sample](reports/06b-aws-deploy.md) was 1,398/7,029 ms over 14 turns with a different mix. Neither internet sample tests the unmerged fixes. In [local interruption tests](../bench/results-07/load.json), waves of three, five and one recovered 9/9 times. Speech onset to server stop message took 3.54/4.89 ms p50/p95, using fixed recognition and eSpeak NG. This excludes speaker drain. Hosted admission remains capped at two.

[Step ledger](../bench/results-07/usage.json) reserved **USD 0.575413692 of 1.00**, including synthetic caller audio, warmup, failed work and USD 0.098794500 for separate text evaluation. Call costs use each run’s ledger delta and summed connected durations of 111.354, 103.642 and 91.398 seconds respectively. [Recorded rates and FX](reports/07-benchmark.md#accounting) exclude AWS, tax and telephony. The demo host is stopped.

### Step 07b · Branch measurements

The [matched loopback replay](../scripts/benchmark/speed.py) kept the same seven-call, nine-prompt plan. The caller voice was Alloy. The assistant streamed Nova audio with reviewed fixed openings cached in RAM. After the change, verified monetary reads used local eSpeak NG, which changes the voice and keeps amounts off the synthesis API. Transcription kept manual commits and low delay. The server starts decoding during silence, buffers possible continuations, and warms one standby connection for overlapping decodes. Only a final transcript can reach the trusted adapter.

| [First meaningful PCM in ms](../bench/results-07b/summary.json) | Before p50 / p95 | After p50 / p95 | Sample size before / after |
|---|---:|---:|---:|
| Local, first reply per synthetic prompt | [1,326 / 4,598](../bench/results-07b/live-before.json) | [1,424 / 1,586](../bench/results-07b/live-after.json) | 9 / 9 |
| Local, all server replies to first send | 1,301 / 4,596 | 1,419 / 3,310 | 9 / 10 |
| Mumbai WSS, same four prompts | [2,390 / 4,760](../bench/results-07/internet.json) | [1,350 / 1,803](../bench/results-07b/internet.json) | 4 / 4 |

**The client samples met both targets.** Local median rose 98 ms. Server p95 for all replies still exceeded three seconds. The final replay had ten server replies for nine prompts. Counting only the first reply can hide a split utterance. The local comparison elicited a clarification. One earlier baseline comparison had a client/server timing discrepancy. [All attempts and limitations](reports/07b-speed-answers.md#results-and-limitations) are retained. Across the server replies, time to final transcription went from 1,230 / 3,208 to 1,331 / 1,727 ms. First synthesis PCM after the trusted decision went from 0 / 3,309 to 0 / 142 ms, rounded to milliseconds from synthesis start, including cache hits.

**Pause safety.** With immediate fake recognition, cut-offs fell from [10/40](../bench/results-07b/pauses-before.json) to [3/40](../bench/results-07b/pauses.json). All three were at 1.2 seconds. None of 36 pauses through one second were cut in the final test. Natural speech remains unmeasured.

**Hosted scope.** The 07 baseline above has nine turns. Its four matching prompts happen to have the same percentiles. On branch commit `aef52b1`, the dispute transfer, Hindi balance with English switch and refusal all passed. The remaining host allowance limited the sample to these three calls. No hosted deposit or debit block retest. At these sample sizes p95 is the maximum. [OpenAI reservations](../bench/results-07b/usage.json) totalled USD 0.910302048 of 1.00 across the whole step, including development text and the hosted delta. The demo instance is [stopped](../bench/results-07b/shutdown.json).

**Next tests.** Run the independent product evaluation once, collect bilingual reference corrections and human timing, and check split turns and voice consistency in longer calls.
