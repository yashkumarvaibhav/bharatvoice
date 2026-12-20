# 12b · Waiting phrases and protected speech

## Progress

- `2b50e66` allowed same-origin images in the [softphone CSP](../../web/softphone.html) for the tab icon. [Demo check passed](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50603298846).
- `75f4263` rendered and cached the 37 fixed Gnani clips. `52ffdb3` added server and player interruption guards. [CI passed](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50603688433).
- `7e94668` added offline Piper and verification of the downloads. [CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50604504944) exposed missing system speech libraries in the keypad fixture and a timing race in a mock interruption.
- `e53f4bf` added the listening script, calibrated the levels and fixed the fixtures. [CI passed](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50604782881) including the real model smoke test inside the demo image.
- Updated the [architecture](../ARCHITECTURE.md), [evaluation](../EVALUATION.md), [runbook](../DEPLOY.md), disclosures and slide 4. Only the speech wording changed in the 15-slide deck. LibreOffice rendered it. The original and edited packages have the same 14 unused slide-master declarations.

Banking, identity verification and queues are SIMULATED. The only paid operation was Gnani TTS for fixed waiting phrases. No OpenAI requests, AWS actions, deployment or merge.

## Waiting and interruption

The [router](../../voice/routing.py) warms [reviewed phrases](../../voice/waiting.py) once per service startup in the background, with at most three Gnani requests in flight. It uses the same model, voice and locale as the normal Gnani reply. Only fully rendered mono signed PCM16 at 16 kHz enters the cache. The persistent key includes the exact phrase, language and audio format as well as the Gnani voice tuple. The hosted path is `/state/.local/state/bharatvoice/waiting/`. A cold, missing or failed cue leaves silence. Slow mode skips these normal-speed clips. No provider fallback or on-demand synthesis can run through the clip lookup.

[Ledger extract](../../bench/results-12b/fillers.json) for scope `12b-voices` on 20 December 2026 recorded **37 settled requests, 705 characters, 1.269 of 30 credits**. There are seven distinct phrases per core language and two per regional language. The [speech ledger](../../voice/speech_usage.py) multiplies character counts by 0.0018 credits. This is an accounting estimate, without an invoice from Gnani. A fresh router read identical bytes with **zero additional requests**. The listening script uses cache-only mode. Deleting the volume or changing the key can incur new charges.

The [server](../../app/live.py) cancels the timer, marks reply onset and rejects late cues even while the writer is still working. [Tests](../../tests/test_waiting.py) include cancellation while an acknowledgement header is awaiting a socket write. The [Chrome test](../../tests/voice.test.js) uses actual Web Audio sources with a simulated WebSocket. It starts a two-second cue and queues another, deliberately omits the usual stop before the reply, checks both stops occur before the reply starts and within **50 ms**, injects a late cue and tests local barge-in. The final view of streamed claims must preserve those claims. The bound covers the player’s stop calls and scheduling. Physical device drain and network travel are outside this check.

## Local speech and privacy

The [protected path](../../voice/private.py) receives the complete checked reply on the server. It bypasses public TTS, shared audio, speculative openings and sentence prefetch. It runs one isolated process per read, writes text only to stdin, discards stderr and resamples 22,050 Hz output to the client format with continuous converter state. No call audio is saved. Barge-in terminates unfinished synthesis. A pre-audio failure or an unsupported language selects system eSpeak NG locally. A failure after the first PCM stops the stream to avoid replaying part of an amount. [Tests](../../tests/test_private_voice.py) exercise protected views including a mixed answer with citations, repeated reads, failure, cancellation, slow mode, labels and resampling.

English uses LJ Speech medium. Hindi and Hinglish use Priyamvada medium. For Hinglish, the local pronunciation table maps Roman Hindi, month names and common banking terms to Devanagari before synthesis. For example, “Aapki” becomes “आपकी” and “EMI” becomes “ई एम आई”. This keeps one voice within the read, preserves dates and amounts, and avoids English pronunciation of Hindi grammar. Digits of masked labels stay separate, including leading zeroes. The displayed text stays unchanged. Unlisted names and unusual mixed-language terms still need listening review.

The two female Piper voices differ from Gnani's Shruthi and Poorvi. A [comparison of sample levels](../../bench/results-12b/levels.json) showed a jump between cues and unadjusted reads. The fixed PCM gains are the median cue RMS divided by the initial read RMS, rounded to two decimals. English uses 0.25, Hindi 0.17 and Hinglish 0.57. There is no per-caller analysis or shared private cache. RMS is a rough proxy for perceived volume. The [final sample levels](../../bench/results-12b/samples.json) vary with synthesis and wording.

The [installer](../../voice/install_piper.py) selects Linux x86_64 or aarch64 from official Piper `2023.11.14-2`. It verifies SHA256 of the archive and each model and config from rhasspy/piper-voices revision `c6f97394e50f7b497d4c739188a49a0f1b532767` before installation. See [third-party licences](../THIRD-PARTY.md), including the Hindi dataset's noncommercial and share-alike terms. The [demo check](../../scripts/demo_check.sh) exercises both models directly as UID 10001 in the read-only x86_64 app image. Runtime synthesis needs no network access. The [aarch64 smoke test](../../bench/results-12b/arm.json) ran the pinned ARM binary locally under QEMU 8.2 with both models and sample SIMULATED balance prompts. Both returned nonempty, even-length raw PCM. This checks the executable and voices only. No ARM image or native AWS host was run.

## Laptop measurements

[Three trials per mode](../../bench/results-12b/piper.json) on Linux x86_64, Intel Core i7-8550U, Python 3.12.3. Each [SIMULATED input](../../scripts/benchmark/private_voice.py) contains 20 whitespace-delimited words before pronunciation expansion. Table cells are medians. Each trial starts a fresh interpreter and Piper child. The OS file cache was left alone.

| Mode | Model load | Peak child RSS | First client-format PCM |
|---|---:|---:|---:|
| English | 1,043.84 ms | 226.24 MiB | 1,493.46 ms |
| Hindi | 835.24 ms | 234.31 MiB | 1,684.03 ms |
| Hinglish | 841.63 ms | 245.00 MiB | 1,816.44 ms |

First PCM runs from before local synthesis through the first nonempty resampled and level-adjusted buffer. It includes process startup and loading. RSS is Linux child high-water memory through exit. A separate empty-input launch supplies Piper's load timer, so do not add it to first PCM. These numbers exclude recognition, bank work, network and speaker playback. They do not predict a native t4g run or concurrent capacity.

## Local listening files

The [sample script](../../scripts/benchmark/voice_samples.py) verifies a SIMULATED caller in an isolated schema, then uses Control and the actual templates. Each read contains the ₹9,164 EMI due 9 September 2027 followed by ₹9,46,213 in the account ending 0001. Only this offline listening script writes those synthetic readings. All six WAVs are git-ignored. The [manifest](../../bench/results-12b/samples.json) records durations, levels and PCM hashes.

| Mode | Piper protected read | Gnani public cue |
|---|---|---|
| English | `bench/local-12b/piper-en.wav` | `bench/local-12b/gnani-en.wav` |
| Hindi | `bench/local-12b/piper-hi.wav` | `bench/local-12b/gnani-hi.wav` |
| Hinglish | `bench/local-12b/piper-hinglish.wav` | `bench/local-12b/gnani-hinglish.wav` |

From a [prepared checkout](../../README.md#quick-start), install the pinned release once for local non-Docker use. Set `DATABASE_URL` to a disposable PostgreSQL database for the sample command. It requires the existing Gnani clip cache and fails on a miss without making provider requests.

```sh
uv run --frozen python -m voice.install_piper
uv run --frozen python -m scripts.benchmark.private_voice
uv run --frozen python -m scripts.benchmark.voice_samples
```

## Checks and limits

- `uv sync --locked`, `npm ci --ignore-scripts --no-audit --no-fund`, `npm test` (8 passed) and `make test` (Ruff lint, formatting, 2,060 pytest passes with disposable PostgreSQL 16 and pgvector). Python 3.12 reports the existing audioop deprecation warning.
- `uv run --frozen python -m scripts.integration` passed all 11 SIMULATED scenarios. `uv run --frozen python -m scripts.live_check` passed. `CAPTURE=1 scripts/demo_check.sh` passed at all seven widths from 360 to 1920. [Phone contact sheet](12b-sheet.jpg).
- Unit CI uses a local Piper double for the keypad and rejects public synthesis. The double-cut fixture now waits for the worker view before mock PCM so the asserted intermediate view exists. It still cuts 10 ms after first PCM. The separate [waiting regression](../../tests/test_waiting.py) covers the race before a final view.
- The recordings have valid nonempty 16 kHz mono PCM. Human intelligibility, perceived voice similarity and actual speaker latency remain unmeasured.
