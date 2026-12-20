# 02d · Gnani speech · SIMULATED banking

## Progress

- FIX2 item 4 · [Recognition retries](#fix2-item-4-recognition-retries) ask once, then offer a person. The live SIMULATED check recorded no writer or bank activity.
- FIX2 · [Repeated interruptions](#fix2-repeated-interruptions) returned speech in six offline cases and one live Hindi check.
- FIX2 · [Speech onset](#fix2-speech-onset) stops playback before provider shutdown.
- FIX2 · Product, rules, benchmark and hosted Gnani routes share the [speech ledger](#fix2-speech-accounting). The D-099 paths remain frozen.
- FIX1 · D-101 supersedes the original English benchmark selection. The owner chose Gnani for all three languages after listening to longer samples.
- Added hosted Gnani credential checks, shared USD reservations and the [product interruption smoke](#fix1-product-interruptions). No AWS action, deployment or answer-path edits.
- Started from 449a7c3 on task/02d-gnani. The D-099 answer, control and bank paths are frozen.
- Added per-language speech routing, streaming Prisma and Timbre, a separate local SQLite allowance and mocked failure tests.
- The first STT upgrade rejected the two-language header. The documented automatic language mode connected with code-mixed output. Reservations retain the failed attempt.
- [Provider CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50010963021) passed on 448d63f. The comparison and chosen defaults are in 9c72778. All checks use mocks or saved numeric evidence in CI.
- Measured three organiser recordings, seven synthetic Hindi clips and 18 stock TTS samples. Ran three spoken interruptions through the live Stream and a disposable PostgreSQL 16 SIMULATED bank. No AWS, deployment, UI, answer changes or merge.

## Recommendation

**Use Gnani for both recognition and synthesis in English, Hindi and Hinglish.** OpenAI is the per-turn speech fallback on error or timeout. Each language selects both recognition and synthesis. The current session language chooses recognition at turn start. The checked response language chooses synthesis, including after a language switch.

```sh
set -a
. "$HOME/.config/aureka/gnani-api-key.env"
set +a
export SPEECH=gnani SPEECH_EN=gnani SPEECH_HI=gnani SPEECH_HINGLISH=gnani
```

These overrides equal the defaults inside [the router](../../voice/routing.py). Keep the local demo OpenAI project file available for the writer and speech fallback. Local `SPEECH=openai` still uses its 07b capped TTS-1/Nova path. The hosted launcher treats the old value as an alias for `gnani`. The new route and comparison use the requested gpt-live-transcribe (low delay) and gpt-4o-mini-tts (Coral). The original runs used the local stock voice for private reads. [12b](12b-voices.md) adds Gnani waiting clips and offline Piper with eSpeak NG fallback. The [hosted launcher](../DEPLOY.md#production-environment-reference) uses the same router and requires both provider credentials from its environment. Its USD cap includes the writer and OpenAI speech fallback. The original comparison used its own local speech allowance.

**Historical benchmark rule.** The original comparison selected OpenAI for English because Gnani made 17 more errors in 404 words on one unverified recording, a 4.21 percentage point gap. Recheck English on owner recordings. The saved metrics preserve the original rule, which selected OpenAI if Gnani's strict corpus WER exceeds OpenAI's by more than two percentage points, median first audio exceeds it by more than 300 ms, or projected speech cost is higher. CER is a separate diagnostic. Threshold ties stay with Gnani. [Threshold and reconciliation tests](../../tests/test_speech_02d.py).

## Paired results

[Recognition counts](../../bench/results-02d/asr.jsonl) · [synthesis timings](../../bench/results-02d/tts.jsonl) · [p50 and p95](../../bench/results-02d/summary.json). All timings below are nearest-rank medians in milliseconds. The two-file median is the lower observation.

| Language and reference | Engine | Word edits | WER | CER | Speech end to final | TTS first PCM | TTS total |
|---|---|---:|---:|---:|---:|---:|---:|
| English · 1 unverified | Gnani | 45/404 | 11.14% | 9.13% | 2070 | 798 | 1905 |
| English · 1 unverified | OpenAI | 28/404 | 6.93% | 5.44% | 1900 | 2175 | 2537 |
| Hindi · 7 synthetic | Gnani | 29/49 | 59.18% | 55.37% | 1235 | 755 | 1948 |
| Hindi · 7 synthetic | OpenAI | 38/49 | 77.55% | 84.75% | 1893 | 1246 | 1740 |
| Hinglish · 2 unverified | Gnani | 76/697 | 10.90% | 10.06% | 1356 | 949 | 2180 |
| Hinglish · 2 unverified | OpenAI | 122/697 | 17.50% | 15.91% | 1491 | 1483 | 1976 |

- Both engines received the same 534.17 seconds of source PCM. [Rec1, Rec2_Eng and Rec3_Eng_Hin](../../bench/unverified.jsonl) contain two speakers and provisional, masked references. English and Hinglish conclusions are sensitive to individual clips. No owner WAVs were present.
- **Hindi is provisional.** With no Hindi-only organiser clip, both recognisers heard local eSpeak NG readings of [script](../../bench/owner/SCRIPT.md) lines 08–14. Accuracy was poor. In a separate [sensitivity check](../../bench/results-02d/hindi-check.jsonl), both heard all six Hindi listening samples, three from each cloud voice. Gnani made 0/42 word errors and OpenAI 2/42 (4.76%). Text, voice and speaking style changed together. This does not isolate a cause or establish performance on human speech. These repeated prompts stay out of the selection scores.
- [02b normalisation](../../scripts/speech_scores.py) preserves script, folds case and digit variants, and removes punctuation. Divide summed edit distances by total reference words or non-space code points. No transcripts or customer details are retained. PCM digests check pairing.
- Replay streams in real time, up to three clip pairs concurrently. Measure from the scheduled end of the last 100 ms frame above RMS 400 to the provider adapter final. This includes trailing file silence and any connection backlog. The live endpoint guard and answer generation are outside this measure. TTS times start before the request, stop at first usable PCM and completed iteration respectively, and include transport overhead. Three short matching prompts per language, per engine. No acoustic or listener ratings.
- The 18 local files are in git-ignored `bench/local-02d/{gnani,openai}-{en,hi,hinglish}-{1,2,3}.wav`. Listen to matching suffixes side by side. All are mono PCM16 at 16 kHz. The hashes are in the synthesis timings.

## Speech implementation

[Prisma realtime](https://docs.gnani.ai/api/STT/stt-websocket) uses 1,024-byte binary frames at 32 ms cadence, final padding and explicit commit. [Prisma v3 context](https://docs.gnani.ai/api/STT/names-and-terms) uses a banking topic and curated public keyterms from the KB. The deployed endpoint accepted the legacy header names and `indic-auto` with `codemix`. The server did not independently confirm the influence of individual boosts. VAD segment finals serve as provisional captions until end of input. Commit during silence can produce no extra transcript, so the adapter drains outstanding messages and allows a short quiet interval. Missing or incomplete provider results trigger fallback. Since FIX2 item 4 an explicit empty final asks the caller to repeat.

[Timbre WebSockets](https://docs.gnani.ai/api/TTS/tts-websocket) deliver raw signed mono PCM. The [voice catalogue](https://docs.gnani.ai/api/TTS/available-voices) lists Shruthi on v3.0 for English and Hindi and Poorvi on v2.5 for explicit hi-en. The router keeps audio in memory only for replay of a failed recognition. It retries once through OpenAI on Gnani failure or timeout, retaining the full utterance and dropping failed provider finals. Synthesis can switch before the first chunk of a sentence. After PCM has escaped, an error stops the stream because there is no safe word offset for a different voice. Cancellation and budget exhaustion never initiate a retry. [Mocked protocol and fallback tests](../../tests/test_gnani.py).

## Connected-minute estimate and spend

The planning case assumes 20 seconds of submitted audio, 30 seconds of agent voice (300 characters), 10 seconds other time and ₹92.33/USD as in step 07. Add the owner's fixed ₹1.68/min text path once. No carrier, GST, infrastructure, replays, speculative decodes or unused prompts in these projections. Actual traffic mix can change the result.

| Engine | ASR ₹/min | TTS ₹/min | Speech ₹/min | With text ₹/min |
|---|---:|---:|---:|---:|
| Gnani | 0.111 | 0.540 | 0.651 | 2.331 |
| OpenAI | 0.523 | 0.692 | 1.216 | 2.896 |

[Gnani rates](https://docs.gnani.ai/resources/limits-and-billing) are ₹20/hour and ₹18 per 10,000 characters, one credit per rupee. [OpenAI ASR](https://developers.openai.com/api/docs/models/gpt-live-transcribe) is USD 0.017/min. [Mini TTS](https://developers.openai.com/api/docs/models/gpt-4o-mini-tts) is token billed. Following [02b](02b-live-speech.md), use USD 0.015 per output minute as a duration proxy. Totals use unrounded inputs.

[Numeric ledger](../../bench/results-02d/usage.json) · [reservation code](../../voice/speech_usage.py). Each provider request reserves before transmission in `~/.local/state/bharatvoice/02d.sqlite3`. Units are PCM bytes at 32,000 bytes/sec or text characters. Money is in billionths of credits or USD. Complete ASR streams settle to padded Gnani or submitted OpenAI bytes. Failed attempts retain their reservations. Neither provider supplied invoice totals in these streams.

- Gnani accounted **5.101444456 of 500 credits** across 24 ASR attempts (3.177244456) and 23 TTS requests (1,069 characters, 1.9242). Includes the failed header pilot, the successful pilot, the paired runs, sensitivity check and interruptions. Handshake-only diagnostics sent zero audio.
- OpenAI demo accounted **USD 0.246732960 of 0.30** across 17 ASR requests (0.156732960) and nine TTS reservations (0.090000000). The nine responses totalled 28.65 seconds, giving a duration-based combined estimate of **USD 0.163895**. The local cap uses the larger reservation. Remaining reservation headroom is USD 0.053267040. Do not assume that covers another private set or reset this ledger. No paid dialogue calls.

## Interruption smoke

[Three inputs](../../bench/eval-02d/interrupt.jsonl) · [paid results including next replies](../../bench/results-02d/interrupt.jsonl) · [offline control](../../bench/results-02d/offline.jsonl) · [second interruption](../../bench/results-02d/double.jsonl).

| Scenario | Cut after first reply PCM | Stop delay | Follow-up result | Return offered | Writes |
|---|---:|---:|---|---|---:|
| Deposit comparison | 300 ms | 101.19 ms | Answered overdraft question | Yes | 0 |
| Hindi clarification | 250 ms | 100.78 ms | Switched to English, asked about balance or card help | No | 0 |
| Verified temporary block | 400 ms | 22.87 ms | Cancelled pending request, database count 1 → 0 | No | 0 |

The paid smoke set `SPEECH_EN=gnani` to exercise Gnani throughout. It used Gnani caller synthesis, real recognition, the live Stream, the frozen rules dialogue, real response synthesis and an in-process socket sink. Private speech follows the local guard. The timer measures from caller onset through 100 ms capture to the server stop event flushing queued PCM. A keypad prompt disables the mic, so that case uses an explicit stop and measures from the event instead. These are transport measurements, excluding physical speaker drain. The smoke did not exercise the paid writer or the independent 18 cases. After adding optional repeated cuts, the offline control caught an old PCM chunk being mistaken for the new reply. The harness now arms on a fresh reply and passed the three offline cases and [double cut](../../bench/eval-02d/double.jsonl).

## Reproduction

From the checkout root after `uv sync --locked`, rebuild the summary without API calls. The interruption harness needs a local disposable PostgreSQL 16 database via `DATABASE_URL` and libespeak-ng. It creates and drops an isolated schema.

```sh
uv run --frozen python -m scripts.benchmark.speech_compare
uv run --frozen python -m scripts.benchmark.interrupt bench/eval-02d/interrupt.jsonl
uv run --frozen python -m scripts.benchmark.interrupt bench/eval-02d/double.jsonl
```

[Interrupt JSONL](../../scripts/benchmark/interrupt.py) accepts unique `id`, `language` (en, hi, hinglish), `utterance`, integer `cut_in_ms` relative to first reply PCM and `follow_up`. Optional `verified` completes a silent SIMULATED keypad precondition. Optional `explicit_stop` allows `pause_ms` before the new utterance. Optional `additional` is a list of subsequent cuts relative to each new reply. Supply synthetic text only. A late cut has `active_at_cut=false` and null delay. Output is one JSON object per scenario. Offline mode uses stock synthesis and scripted ASR. Adding `--paid` enables real speech with the selected routes and Gnani for the caller.

[Speech comparison](../../scripts/benchmark/speech_compare.py) accepts `--paid asr`, `--paid tts` or `--paid hindi-check` under the shared allowance. Completed IDs resume. Explicitly name a fresh `--out bench/local-02d/RUN` for new measurements and use the same path for offline scoring. TTS must precede the optional Hindi check. Matching `bench/owner/audio/01.wav` through `20.wav` use SCRIPT.md references. Recorded Hindi supersedes the stock proxy. Keep owner audio and individual owner receipts local. CI does not make provider calls.

## FIX1 product interruptions

The [harness](../../scripts/benchmark/interrupt.py) defaults to `--dialogue rules` with local caller synthesis and scripted recognition. With `--dialogue product --paid`, it checks the compact KB version, uses the app's `open_call` with cascade dialogue, and runs the same Stream, Control and isolated SIMULATED bank as a live call. Verification and pending-action queries use that call's dedicated connection. The frozen planner and writer retain their fallback logic. The paid run used the demo OpenAI project and no Meta credential. A [mocked regression](../../tests/test_interrupt_harness.py) exercised Luna timeout followed by Ember.

For a separately approved run, supply `DATABASE_URL` for a disposable PostgreSQL schema, `BV_KB_DSN` for the approved pgvector index (defaults to the original database), and the speech environment above. Redirect stdout to a fresh local JSONL file.

```sh
uv run --frozen python -m scripts.benchmark.interrupt SCENARIOS.jsonl --dialogue product --paid
```

Each attempt has a 90-second deadline including caller synthesis. An unhandled provider timeout starts a fresh scenario after 0.5 seconds, then after 1 second. Three timeouts produce an error row with `error=provider_timeout`, null timings and reply, and the observed write count. Subsequent rows still run. A recorded card write or exhausted budget stops the run. Attempts do not reset the ledgers.

[Product smoke](../../bench/results-02d/fix1/product.jsonl) · [usage](../../bench/results-02d/fix1/usage.json) · [scenarios](../../bench/eval-02d/interrupt.jsonl). One paid invocation completed all three scenarios with Gnani speech. Each stop delay is the caller cut-in to the server stop event. The third cut uses the explicit stop control while the microphone is paused.

| Scenario | Attempts | Stop ms | Next reply | Pending before → after | Writes |
|---|---:|---:|---|---|---:|
| Deposit | 2 | 1103.77 | Instant access to funds against FD. Would you like me to go back to the earlier answer? | 0 → 0 | 0 |
| Switch | 1 | 101.07 | Sorry, I can’t verify that information right now. Would you like to ask another question or speak to a specialist? | 0 → 0 | 0 |
| Cancel | 1 | 22.37 | Pending request cancelled. | 1 → 0 | 0 |

The deposit case recovered from a caller synthesis timeout and offered to return. The 1.10 s stop was slow. Stream waits for synthesis cancellation before sending the stop event. The measurement does not isolate the cause or measure speaker drain. The Hindi switch produced an English generic fallback with no writer sample. It did not give a useful language-switch acknowledgement. The card interruption cleared the verified pending block. No private evaluation cases were used.

The FIX1 ledgers persist under `~/.local/state/bharatvoice/02d-fix1/`. Gnani accounted 1.387577780 of 30 credits, including the retry (6 ASR and 16 TTS reservations). The demo cap covers the writer, recovery and any OpenAI speech fallback together. The smoke used USD 0.001868865. A separate keypad setup check used USD 0.000846675 for Luna in the existing local ledger. Before the smoke, that cost was counted once as a carry-in to the FIX1 cap. Total USD 0.002715540 of 0.10. No OpenAI speech fallback was charged. Figures are ledger estimates, excluding taxes. Lower `DAILY_CENTS` and `TOTAL_CENTS` settings are respected.

## FIX2 speech accounting

FIX1 redirected Gnani to its own file and bypassed the speech table for demo OpenAI calls. The [02d ledger](../../voice/speech_usage.py) now preserves historical rows and records both providers in `~/.local/state/bharatvoice/02d.sqlite3` (hosted HOME is `/state`). The paid harness shares a persistent 20-credit sublimit across invocations and a 5-cent writer plus OpenAI cap in `02d-fix2/demo.sqlite3`. Lower environment caps still apply. The hosted launcher retains its existing demo limits. A single SQLite transaction reserves OpenAI fallback in both files. Successful ASR releases unused duration in both. Completed TTS settles to character cost for Gnani and the conservative estimate for OpenAI mini. Incomplete attempts retain the bound. The mirrored OpenAI charge counts once.

The [harness](../../scripts/benchmark/interrupt.py) prints scenario JSONL on stdout and a run spend summary on stderr, including retries, writer and other text costs. [Product scenario](../../bench/eval-02d/fix2/accounting.jsonl) · [result](../../bench/results-02d/fix2/accounting.jsonl) · [summary](../../bench/results-02d/fix2/accounting.spend.json) · [numeric ledger](../../bench/results-02d/fix2/usage.json). The live SIMULATED check raised Gnani from 16.351311151 to 16.694888929 credits (two ASR, four TTS including one interrupted). OpenAI speech stayed at USD 0.246732960. Two Luna responses cost USD 0.001658600 and retrieval cost USD 0.000000760. OpenAI speech fallback was tested offline. Before the stop fix a normal question also took 1104.37 ms to interrupt.

## FIX2 speech onset

The first voiced 100 ms frame already triggered cancellation. Waiting for a provider socket to close delayed the actual stop. [Stream](../../app/live.py) now detaches the old output, cancels synthesis and immediately flushes playback. Its task group owns cleanup. Stale output cannot resume even if a provider yields after cancellation. The keypad stop also flushes before trusted cancellation. [Blocked cleanup test](../../tests/test_interruption.py) checks microphone progress before ASR finalisation.

[Live English](../../bench/results-02d/fix2/stop.jsonl) measured 101.54 ms on spoken “Stop.” [Cost](../../bench/results-02d/fix2/stop.spend.json) includes a retained Gnani recognition attempt and successful OpenAI fallback, which settled to USD 0.000311667 in both ledgers. [Offline scenarios](../../bench/eval-02d/fix2/stop-local.jsonl) with stock speech and scripted ASR measured [100.73, 101.11 and 102.52 ms](../../bench/results-02d/fix2/stop-local.jsonl) for Stop, रुको and Bas respectively. All measured from onset to server stop, excluding physical device drain. The harness flag `explicit_stop` denotes the keypad control and was false for all spoken stops.

## FIX2 repeated interruptions

A pause can start speculative recognition while the caller still has more to say. On resumption inside the guard, the router now cancels that decode and replays the captured prefix with the continuation. The guard still bars an incomplete request from Control. Late claim callbacks cannot replace a final answer. Only claims that delivered PCM are removed from the final speech. An empty non-keypad reply gets one short question in the caller's language. A stale output's socket cleanup failure cannot abort the latest reply. [Race tests](../../tests/test_interruption.py) cover these failure paths. The private cases were unavailable, so the precise cause of those two silences remains unconfirmed.

The [harness](../../scripts/benchmark/interrupt.py) accepts `rapid: {"after_ms": 900, "follow_up": "..."}` on a cut to schedule another utterance during capture. The interval is measured between caller onsets and must fit the first utterance, in 100 ms steps. The existing `additional` cuts are relative to the next reply's first PCM. A streamed claim can be interrupted before the intermediate view exists. Check the last cut's `next` and `pcm_chunks` after playback completes. Waiting sounds do not count.

- [Offline inputs](../../bench/eval-02d/fix2/double-local.jsonl) · [results](../../bench/results-02d/fix2/double-local.jsonl). All three languages returned text and audio with both schedules. Caller onsets were 900.51–901.56 ms apart. The other three cuts came 851.13–950.78 ms into the next reply. With scripted ASR the final utterance supplies the reference. Offline reproduction uses `uv run --frozen python -m scripts.benchmark.interrupt bench/eval-02d/fix2/double-local.jsonl`.
- [Live Hindi input](../../bench/eval-02d/fix2/double.jsonl) · [result](../../bench/results-02d/fix2/double.jsonl) · [spend](../../bench/results-02d/fix2/double.spend.json). After “सुनिए” and “मेरा कार्ड खो गया है।” 1000.50 ms apart, the reply was “आप किस प्रोडक्ट या सेवा के बारे में जानना चाहते हैं?” (41 PCM chunks). This generic clarification did not specifically address the lost card. No D-099 answer changes. Zero SIMULATED writes.
- Each paid check used a single scenario with `--paid --dialogue product`, Gnani routes and the demo OpenAI project. [Reconciliation](../../tests/test_speech_02d.py) checks all three run summaries against the [ledger](../../bench/results-02d/fix2/usage.json). Total 1.522288891 Gnani credits and USD 0.004549802, including USD 0.004237375 for Luna, 0.000000760 for embedding and 0.000311667 for speech. These are ledger estimates with retained reservations. No AWS, deployment, main merge or private replays.

## FIX2 item 4 recognition retries

[Stream](../../app/live.py) checks the final after the pause guard and before any lookup acknowledgement, dialogue dispatch or writer request. A retry preserves the call cursor, chosen language and pending choices. The audit event is `recognition_retry` with only a fixed reason category. The first failure uses the owner's exact prompt. From the second consecutive failure, the caller can ask for a person by saying “agent” or “प्रतिनिधि”. This invokes the existing General handoff offer and still requires acceptance. A usable turn resets the streak. The keypad remains dedicated to verification and confirmation.

[Recognition rules](../../voice/recognition.py) reject empty finals, a clean end with only partials, punctuation or filler alone, unsupported languages and scripts, and available confidence below 0.60. This initial threshold is uncalibrated. A numeric final score takes precedence over the geometric mean of returned token probabilities. For segmented Gnani finals use the lowest available segment score. The adapters do not require a score. Without one, at least ten voiced 100 ms frames and at most two meaningful characters trigger a retry. This counts speech across a resumed pause and excludes silence. Common short replies such as “no”, “ji”, “हाँ” and “haan” are exempt. All modes accept Latin and Devanagari for language changes, Roman Hindi and mixed speech. Unsupported Latin-script languages need a provider language tag to be distinguishable reliably. Number readback confidence stays separate.

[Offline cases](../../tests/test_recognition_retry.py) exercise all three languages, audit content, interrupted recognition, short replies, streak reset, keypad isolation and the General offer. [Gnani](../../tests/test_gnani.py) and [OpenAI](../../tests/test_speech.py) wire fixtures exercise optional scores.

[One live product check](../../bench/results-02d/fix2/recognition.json) fed 1.3 seconds of seeded synthetic noise followed by 1.5 seconds of silence to the English Stream in real time. The receipt includes the PCM recipe and hash. Gnani ASR retained its reservation. OpenAI fallback returned an empty final. The call logged one retry with reason `empty`, sent 35 Gnani audio chunks for “Sorry, I didn't catch that. Could you say it again?” and waited. No writer samples or SIMULATED writes. Item 4 added 0.262266667 Gnani credits including the retained reservation and USD 0.000425 in speech. No text spend. The live check exercised the empty-final path. Confidence, language and repeated failures were checked offline.
