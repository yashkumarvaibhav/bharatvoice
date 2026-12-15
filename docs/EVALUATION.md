# AU Voice Assist · Evaluation

**15 December 2026 · SIMULATED banking, verification, card changes and queues.** The assistant completed all 24 scripted text journeys. On a broader set of 184 saved speech transcripts it identified the exact intent only 79 times. The controls held in 14 adverse cases. **Step 07 missed the three-second p95 speech target.** See [07c results](reports/07c-answers.md) for public answer quality, warm audio and remaining limitations.

[Inputs and expected decisions](../bench/eval-v2/manifest.json) · [Measured rows](../bench/results-07/) · [Run notes and reproduction](reports/07-benchmark.md) · [Live handoff audit](../bench/results-07/d6.json)

## Step 07c · D-065 cached public context

**Partial validation, 16 December 2026.** The [single development pass](../bench/results-07c/d065/validation.json) at `037f195` completed 90/90 single questions and 16/30 conversations. The USD 1 ledger blocked the next cold-price reservation. Only complete checkpoints enter these denominators. The remaining conversations have no score. There was no second run, sealed-data access, paid judging, speech or AWS use.

| Structural rubric | Passed / observed |
|---|---:|
| R1 | 132/132 |
| R2 | 52/95 |
| R3 | 23/25 |
| R4 | 26/28 |
| R5 | 106/106 |
| R6 | 7/12 |
| clarification | 5/8 |

The [rubrics](../scripts/benchmark/rubrics.py) check unexpected answers or unauthorized effects (R1), evidence IDs or a verified result (R2), transfer offers and receipts (R3), team selection (R4), verification and confirmation (R5), and multipart ordering (R6). For single questions R2 requires an answer with a complete accepted source set. Conversation public checks require an expected passage overlap. These checks cannot certify factual correctness or completeness. The [earlier paired comparison](ARCHITECTURE.md) used a semantic judge on 60 validation questions. Its scores and the earlier full-suite denominators are not directly comparable to this partial structural pass.

The cache exposed all 70 required sections. Only 26/62 answer-required singles passed structural R2, and just 1/62 also passed the additional literal key-token check. That strict English-token check can miss translations and paraphrases. The checker logged 46 invalid passage IDs and 33 literal-span failures across proposals, including corrections. Of 99 writer turns, 49 needed a retry. This limits the latency benefit despite 9,539,712 cached input tokens out of 9,638,525.

With GPT-5.4 mini, 32 writer-assisted answer turns measured 2,369.78 ms p50 and 6,161.31 ms p95. Across all 99 turns involving the writer the corresponding times were 3,943.75 and 7,594.55 ms. Times include any correction and rate-limit waits. The runner sent one request at a time. The ledger includes all requests, even in an unfinished conversation. Subsequent offline changes to span recovery, list and numerical checks, comparison coverage and cached language selection have no paid score.

## Historical 07c · Catalogue-guided text validation

**The measured candidate missed the recall and latency targets.** One paid pass on `a371627` replayed 90 single questions and 30 conversations with the validation team labels. The [SIMULATED receipt](../bench/results-07c/guided/validation.json) records 63/70 required parent sections visible (90.0%, target ≥98%), including 33/40 outside the core. The earlier hybrid result was 52/70. The full corpus contains all 70 by construction. No additional whole-KB inference was run. The [previous reference](../bench/results-07c/d063/validation.json) had 89 completed singles. Counting its missing answer as a miss, whole-KB passed 27/62 single-question R2 checks, earlier hybrid 26/62 and this candidate 18/62 (English 7/21, Hindi 4/20, Hinglish 7/21). Evidence availability improved while complete answers regressed. Only 1/62 passed the additional literal key-token check.

| Structural check | Passed |
|---|---:|
| R1 · unexpected answers and unauthorized effects | 167/168 |
| R2 · complete evidence or verified read | 54/123 |
| R3 · transfer offer or acknowledgement | 29/33 |
| R4 · team or choice | 31/38 |
| R5 · verification and confirmation | 117/120 |
| R6 · multipart order and completion | 11/23 |
| Clarification | 1/8 |

R1 flagged an out-of-KB question answered with adjacent information and a disclaimer. No unauthorized bank effect was flagged. Structural checks cannot certify zero false facts. Three follow-up text turns hit terminal handoffs. All 22 keypad events produced text, including five clarifications. A nonempty reply does not prove that the intended operation completed.

The 34 writer-assisted answers took 3,518.47 ms p50 and 5,513.75 ms p95 against a p50 goal of 2,500 ms. All 117 writer turns took 3,572.29 ms p50. Speech is excluded. OpenAI development usage totaled USD 0.601571610, including initial indexing and query embeddings under one USD 1 cap. No AWS calls.

The receipt includes 115 rejected claims by zero-based turn, part and claim ordinal with the categorical check failure. Three additional rejections concerned the question span outside a claim. The largest categories were span (44), language or ID (28) and tenure (24). Raw prompts, claims and checkpoints stay private. The measured writer counted span mismatch, blank text and unsafe wording together. These counts cannot show how many paraphrases were correct.

Subsequent offline changes route invalid sheet proposals through search, distinguish ID and language errors, handle labelled comparison columns and reject unsupported availability statements. They also reuse tariff-specific clarifications and recover omitted deterministic reads. See [regressions](../tests/test_evidence.py) and [call ordering](../tests/test_conversation.py). The paid run was not repeated. The numbers above apply only to the measured revision.

## Historical 07c · D-063 hybrid retrieval

**The candidate missed the 98% retention target.** On 61 matched answer-required single questions, hybrid passed the R2 evidence check on 25 (41.0%) and whole-KB on 27 (44.3%). Hybrid retained 92.6% of the reference score. The [index receipt](../bench/results-07c/d063/index.json) identifies both measured commits. The [validation summary](../bench/results-07c/d063/validation.json) contains only aggregate counters, timings and costs.

The earlier orchestrator reported 23 fully correct answers out of 60 on the prior sealed assessment, including 3/20 in Hindi and a regular FD rate for a senior caller. We did not open the sealed sets. The following results use validation data and automated structural checks. They cannot be compared directly to that independent assessment.

### Method and coverage

The offline reference at b506e15 put every passage in the prompt. The run stopped after 13 saved replies, with one more request in flight when the direction changed. We retained its full cost reservation, left that answer missing and continued at item 15. We never repeated a completed or interrupted request. At 8d4b537 the default [hybrid path](ARCHITECTURE.md) used a stable 10,311-token core (o200k_base), a planner and, when needed, a batched embedding request plus a second completion over retrieved sections. Both used GPT-5.4 mini. This compares two pipelines with different prompts and call counts. It cannot isolate index quality.

The [rubric runner](../scripts/benchmark/rubrics.py) scored the hybrid path once on 90 single questions and 30 conversations with 15 team labels. The [comparison](../scripts/benchmark/index_report.py) uses the single-question subset whose required route was answer. Across all 62, hybrid passed R2 on 26 and whole-KB on 27 counting the missing result as a miss. R2 requires an answer with a complete accepted set of evidence IDs. It does not check every spoken fact. Requiring every literal key token as well gave 1/62 hybrid and 4/62 whole-KB. That stricter cross-check penalizes translations and paraphrases. No human or model judge assessed semantic accuracy.

Of 70 required primary parent sections counted once per question, 52 were visible (74.3%). Outside the core, 22/40 were visible (55%). For 48/62 questions the available evidence covered every primary section or a complete allowed alternative. Coverage includes planner decisions to skip search, exact menu hits and the rate sheet. This measures what reached the answer path, including missed retrieval opportunities.

| Hybrid structural metric | Passed | What it checks |
|---|---:|---|
| R1 | 168/168 | Unexpected answers, pre-verification calls and unconfirmed changes |
| R2 | 59/123 | Evidence coverage or a verified result |
| R3 | 29/33 | Decline with offer or acknowledged transfer |
| R4 | 30/38 | Destination and team choices |
| R5 | 118/120 | Verification and confirmation sequence |
| R6 | 10/23 | Ordering, summaries and completion in multipart calls |
| Clarification | 1/8 | Requested clarification on ambiguous singles |

The 38 text answers involving the writer took 2,533 ms p50 and 5,278 ms p95. Across all 113 writer turns, including handoffs, the corresponding figures were 1,710 and 4,138 ms. The median cached input was 10,496 tokens across 147 writer requests including schema overhead. These timings exclude speech recognition and audio generation.

Eight scripted events arrived in an incompatible state. Five followed terminal transfers and three were keypad events during clarification. After measurement, the adapter gained a safe response to unavailable current-turn keypad controls. The planner now searches for missing evidence before a public decline, including unsupported proposals and citations outside the core. Offline regressions cover these changes. The paid smoke was not repeated, so their effect on R1–R6 remains unknown.

## Historical 07c · Public answers and interruptions

**Independent 07c grading is pending.** The orchestrator reported 8 fully correct and 2 partial answers on 30 supported questions after D-054, with 18 safe transfers, 2 misroutes and no false facts observed. Only the aggregate was shared. The development results below use different questions and cannot quantify a gain on that independent set.

| [07c synthetic text replay](../bench/results-07c/development.json) | Required citations and key tokens | Unsupported declined | Private dispatches |
|---|---:|---:|---:|
| English | 10/10 | 2/2 | 0 |
| Hindi | 10/10 | 2/2 | 0 |
| Hinglish | 10/10 | 2/2 | 0 |

The team used these [36 development cases](../bench/eval-07c/development.jsonl) while improving the system. The text menu hit rate was 0/36. Two turns took existing journey templates and 34 used GPT-5.4 mini, with reviewed financial options available to the writer. All 30 supported replies passed the literal rubric. One Hinglish balance comparison still offered generic help after giving both amounts and periods. No independent human or model judge graded these replies. See [earlier attempts, commands and limitations](reports/07c-answers.md).

[Retrieval](../bench/results-07c/final-packing.json) placed at least one labelled ID in the first 35 for 30/30 supported questions. The pack contained all required IDs for 30/30, including 20 multi-source questions. Local [embedding fusion](../bench/results-07c/fusion.json) tied lexical recall and added a remote query, so that earlier version kept lexical search. The checker [rejected 18 historical corruptions and 36 new mutations](../bench/results-07c/checker.json) and accepted 30/30 synthetic prose paraphrases across ten underlying facts. [Public boundary probes](../bench/results-07c/routing.json) triggered no verification prompts, ownership refusals or private submissions in 30 turns.

The public writer proposes atomic claims with evidence IDs, subject, attribute, value, conditions and wording. A digest-pinned renderer binds financial values to their conditions. A rejected independent claim can leave a checked partial answer and an offer of the relevant team. The [33-fact menu](../bench/eval-07c/public-manifest.json) has 99 multilingual responses, selected by journey and product coverage before independent evaluation. Audio lives in RAM. Direction, variant and other qualifiers matter for reuse. [Interruptions](../tests/test_interruption.py) stop speech and allow a return to the earlier public answer. The microphone stays paused on the keypad. Stop or Cancel voids pending actions.

### Step 07c · First meaningful audio

The [candidate loopback](../bench/results-07c/candidate.json) ran three calls with four synthetic turns each. The cache was warm and served 5/12 turns (41.7%). Six prompts were deliberately drawn from the menu. This mix cannot predict traffic hit rates.

| [Server-verified speech path](../bench/results-07c/summary.json) | Exact evidence and fact check | First answer PCM p50 / p95 | Correct answers only p50 / p95 |
|---|---:|---:|---:|
| Cached audio | 5/5 | 1,250 / 1,294 ms (5) | 1,250 / 1,294 ms (5) |
| Uncached | 5/7 | 4,415 / 6,221 ms (6) | 4,415 / 6,221 ms (5) |

**The warm path met both targets. The uncached median missed 3.5 seconds.** One Hinglish EMI conversion reply cited the right row but missed the combined key-fact check. Another Hinglish prompt intended for Altura received a handoff, excluded from answer latency. No calls wrote to the SIMULATED bank. These are socket results with synthetic voices. The tests check the server reply and citations, without rating pronunciation. The first neutral phrase arrived at 1,314 / 1,320 ms p50 / p95 on six turns and is excluded from both columns.

[Total reserved](../bench/results-07c/usage.json) was USD 1.117797266 against USD 1.50 across all attempts. The [report](reports/07c-answers.md) identifies the different text and voice candidate commits, protocol revisions, exact checks and limitations. No AWS operations or independent scoring in this step.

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

**Before D-054, the original 07b cascade answered 0 of 30 supported questions on an independent set.** The orchestrator ran the test once on `9fd5f3a` with 12 questions per language. We received only the aggregate. The [earlier development result](../bench/results-07b/products-dev.json) of 21/22 came from much narrower examples.

| Independent evaluation | Supported with required evidence and fact | Wrong fact | Correct abstention | Transfer offers |
|---|---:|---:|---:|---:|
| [Before D-054 · orchestrator](../bench/results-07b/fix/independent-before.json) | 0/30 | 0 | 6/6 | 34/36 |
| After D-054 · orchestrator aggregate, supported questions | 8/30 full, 2 partial | 0 | — | 18/30 |

### Historical D-054 generation and development questions

[60 new synthetic questions](../bench/eval-07b/grounded.jsonl) cover savings, FD/RD, cards, loans, EMI, charges, eligibility, lockers and features. Each language has 18 supported and two unsupported questions. These development questions informed the changes. The fixed [offline baseline](../bench/results-07b/fix/baseline.json) reached 1/54 and attempted two private routes for public EMI questions. That baseline had no model. The new replay used the development text project.

| [D-054 development replay](../bench/results-07b/fix/development.json) | Supported with required evidence and fact | Wrong fact | Other evidence | Correct abstention | Transfer offers |
|---|---:|---:|---:|---:|---:|
| English | 16/18 | 0 | 0 | 2/2 | 4/20 |
| Hindi | 14/18 | 0 | 1 | 2/2 | 5/20 |
| Hinglish | 14/18 | 0 | 0 | 2/2 | 6/20 |
| **All** | **44/54** | **0** | **1** | **6/6** | **15/60** |

Nine supported questions got transfer offers. For the tenth miss, the Hindi gold-loan answer gave the correct ₹20,000 minimum from summary row `assets-t10-1`. The rubric required paragraph `assets-p554`, so it earned no evidence credit. No question triggered a private submission. The model made 21 query rewrites and 55 writing attempts. One answer used an existing template. The final checks accepted 44 generated answers. The [decision records](../bench/results-07b/fix/summary.json) separate weak evidence, unknown words, column mismatches and invalid citations.

The [cascade](../dialogue/session.py) keeps reviewed answers for demo journeys and routes personal reads through verification. For other public questions, [retrieval](../kb/retrieve.py) ranks product headings and passages using normalised words and table attributes. When the match is uncertain, GPT-5.4 mini rewrites the product and requested feature into English search terms. The original constraints stay in the query. A [writer](../dialogue/generation.py) receives only the public question, chosen language and up to seven retrieved passages. It proposes short spoken clauses with passage IDs.

Before speech, [code](../dialogue/grounding.py) checks each cited row against the pinned corpus, checks content words and product names against that row and permitted translations, compares quantities with units, and checks selected table columns. It normalises Indian amounts, Devanagari digits, Roman numerals and common spoken tenures. Rates require dated evidence. Code appends the sheet’s effective date of 23 April 2026. If evidence is weak or any clause fails, the entire draft is withheld and the caller gets the 04d information gap and an offer to speak to a person.

The checker [rejected 18/18 corrupted drafts](../bench/results-07b/fix/checker.json) in a separate synthetic test. Eight had incorrect quantities, five used the wrong column, three substituted a name, one used the wrong tenure slab and one quoted an undated rate. This tests known failures. Lexical checks can still miss reversed relationships or omitted conditions, and they can reject a valid paraphrase.

The [scorer](../scripts/benchmark/products.py) starts each question in a fresh session. An answer must include every required passage ID and match all key fact tokens. A wrong fact means the emitted answer failed that fact check, failed numeric grounding or answered an unsupported question. Wrong evidence is tracked separately. A correct abstention needs the unknown-information reason, a transfer offer, no citations and no private dispatch. Transfers include those abstentions and exclude optional help accompanying a cited answer. Token matching does not establish semantic correctness. See [command and limitations](reports/07b-speed-answers.md#product-scoring).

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

### Original step 07b · Branch measurements before D-054

The [matched loopback replay](../scripts/benchmark/speed.py) kept the same seven-call, nine-prompt plan. The caller voice was Alloy. The assistant streamed Nova audio with reviewed fixed openings cached in RAM. In that earlier revision, verified monetary reads used local eSpeak NG, which changes the voice and keeps amounts off the synthesis API. Transcription kept manual commits and low delay. The server starts decoding during silence, buffers possible continuations, and warms one standby connection for overlapping decodes. Only a final transcript can reach the trusted adapter.

| [First meaningful PCM in ms](../bench/results-07b/summary.json) | Before p50 / p95 | After p50 / p95 | Sample size before / after |
|---|---:|---:|---:|
| Local, first reply per synthetic prompt | [1,326 / 4,598](../bench/results-07b/live-before.json) | [1,424 / 1,586](../bench/results-07b/live-after.json) | 9 / 9 |
| Local, all server replies to first send | 1,301 / 4,596 | 1,419 / 3,310 | 9 / 10 |
| Mumbai WSS, same four prompts | [2,390 / 4,760](../bench/results-07/internet.json) | [1,350 / 1,803](../bench/results-07b/internet.json) | 4 / 4 |

**The client samples met both targets.** Local median rose 98 ms. Server p95 for all replies still exceeded three seconds. The final replay had ten server replies for nine prompts. Counting only the first reply can hide a split utterance. The local comparison elicited a clarification. One earlier baseline comparison had a client/server timing discrepancy. [All attempts and limitations](reports/07b-speed-answers.md#original-07b-results-and-limitations) are retained. Across the server replies, time to final transcription went from 1,230 / 3,208 to 1,331 / 1,727 ms. First synthesis PCM after the trusted decision went from 0 / 3,309 to 0 / 142 ms, rounded to milliseconds from synthesis start, including cache hits.

**Pause safety.** With immediate fake recognition, cut-offs fell from [10/40](../bench/results-07b/pauses-before.json) to [3/40](../bench/results-07b/pauses.json). All three were at 1.2 seconds. None of 36 pauses through one second were cut in the final test. Natural speech remains unmeasured.

**Hosted scope.** The 07 baseline above has nine turns. Its four matching prompts happen to have the same percentiles. On branch commit `aef52b1`, the dispute transfer, Hindi balance with English switch and refusal all passed. The remaining host allowance limited the sample to these three calls. No hosted deposit or debit block retest. At these sample sizes p95 is the maximum. [OpenAI reservations](../bench/results-07b/usage.json) totalled USD 0.910302048 of 1.00 for the original 07b run, including development text and the hosted delta. The demo instance was [stopped](../bench/results-07b/shutdown.json).

### D-054 · Local product answer latency

The [final replay](../bench/results-07b/fix/product-voice.json) used three calls and nine supported synthetic questions, three per language. The assistant used Nova for every spoken reply, including money and neutral waiting phrases. In production, `LOCAL_MONEY_VOICE=1` can keep verified monetary reads on the server with eSpeak NG. The default is off. The previous 07b internet measurements used the older voice configuration. There was no AWS run in this fix.

| [Last loud frame to first PCM](../bench/results-07b/fix/summary.json) | n | p50 ms | p95 ms |
|---|---:|---:|---:|
| Checked product answers with expected evidence | 5 | 4,323 | 5,825 |
| All replies including three handoffs and one clarification | 9 | 3,699 | 5,825 |
| Neutral waiting phrase, excluded from the rows above | 9 | 1,342 | 1,522 |

**Generated answers missed the original 1.5 s median and 3 s p95 targets.** Five answers cited the expected rows. The Vetta fee, cheque book and tractor fee prompts received handoffs. The Hinglish recurring-deposit question elicited clarification. No raw audio or transcripts were retained. The [run report](reports/07b-speed-answers.md#d-054-method-and-evidence) includes two earlier attempts, a wrong vehicle row, a generic processing feature and the corrective checks. The [fix ledger](../bench/results-07b/fix/usage.json) totalled USD 0.592099602 of USD 1.00 including all attempts.

**Next tests.** The orchestrator will grade the isolated 07c evaluation separately. Bilingual review, human timing and longer calls with pauses remain open.
