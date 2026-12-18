# 02b Live speech · SIMULATED banking

## Progress

- Started at cf3baea. Checked M-02 SSO TeamDeveloper, M-05 Mumbai, M-11/12/13 on-demand only, M-17 no credentials in Git and M-20 no cloud storage.
- J6 preserves the audit decision PENDING for a lost response. Only RECORDED with the matching request, suffix and expected block state allows the adapter to announce the rechecked state and offer Cards.
- [J6 CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49273452912), [provider CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49275016865) and [socket CI](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49275860059) passed.
- Reused the owner's durable Kajal PCM copy after the spending change. No further synthesis through Polly. All 19 group/language cells represented. Owner audio deferred to 02c.
- Merged origin/main at 40619ec, removed full captures from the Git tree and enabled CI capture before artifact upload. Local checks cover all seven widths.
- OpenAI completed all 184 saved Kajal files and Rec1–3. The [live socket replay](../../bench/results/smoke-openai.json) sent TC1.02-en and received 18 nonempty partial captions, a verification prompt and reply audio. It stopped before keypad entry. Both greeting and reply played through the streaming API. The test checked returned PCM bytes, without a human listening test.
- Transcribe [first attempt](../../bench/results/smoke-aws.json) and [authorised retry](../../bench/results/smoke-aws-retry.json) closed during input. [Offline replay after the fix](../../bench/results/duplex-replay.json) passed. No further AWS calls are authorised in 02b.
- CPU small completed the full set and remains the offline fallback. Both GPUs were occupied during the [first round](../../bench/results/gpu-check.csv). GPU 0 became idle during the second round.

## Live recommendation

Use `SPEECH=openai` for the next live rehearsal with synthetic callers. It returned both captions and audio through the real local socket, and its strict WER on the same 29 files was 23.0% versus Transcribe’s 28.6%. The tradeoff is time to first partial, 2.03 s median versus 0.86 s. Keep Transcribe as a candidate pending an authorised post-fix smoke. Reserve the borrowed GPU for development. The dialogue rules still miss critical details even with the reference text, so restrict the rehearsal to verified journeys and keep the human handoff available.

## Results and decision

[Matched and full tables by language and test group](../../bench/results/comparison.md) · [raw counts and timings](../../bench/results/summary.json)

| Set | Engine | Files | WER | CER | Correct language | First partial p50/p95 ms | Final p50/p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|
| Optimistic matched | Transcribe | 29 | 28.6% | 35.1% | 24 | 856 / 2058 | 350 / 1951 |
| Optimistic matched | OpenAI | 29 | 23.0% | 24.9% | 22 | 2034 / 3121 | 906 / 1143 |
| Optimistic full | OpenAI | 184 | 17.4% | 20.8% | 147 | 2014 / 2295 | 909 / 1112 |
| Organiser unverified | OpenAI | 3 | 14.1% | 14.7% | 3 | 2892 / 3919 | 954 / 954 |
| Optimistic matched | CPU small | 29 | 39.7% | 37.7% | 26 | 5501 / 11795 | 6577 / 18991 |
| Optimistic full | CPU small | 184 | 47.5% | 40.2% | 171 | 5661 / 9094 | 7011 / 14814 |
| Organiser unverified | CPU small | 3 | 47.7% | 40.6% | 1 | 21501 / 47601 | 39991 / 133953 |

Seven full-set CPU files had no nonempty partial. All had a final. Kajal initial read was 134 / 212 ms across all 184 saved turns. Synthetic browser stop dispatch was 170 / 202 ms across seven widths. No repeated Kajal synthesis. The CPU smoke heard TC1.02-en and returned a spoken clarification. It does not establish that the requested balance journey completed.

### Why the Transcribe smoke closed

The first server suppressed exception details. The free [duplex regression](../../tests/test_streaming.py) showed an optional empty SDK transcript caused an AttributeError and close 1011. The adapter now skips empty events and distinguishes service errors. Tests exercise delayed opening, concurrent audio send, partial and multiple final segments, end of input, stream termination and errors. Only exception classes are logged.

The single paid retry then returned `received 1011 (internal error) RuntimeError; then sent 1011 (internal error) RuntimeError`. No AWS access or quota message surfaced. Replaying the measured speech mask from TC1.02-en reproduced the same RuntimeError. Its internal 700 ms pause exceeded the old 600 ms endpoint. When the first result arrived quickly, the remaining audio started a second stream and the local one-start guard raised before sending it. The regression recorded two start attempts. The revised 900 ms endpoint recorded one. A full local replay used the saved PCM, fake SDK, real WebSocket, Session, disposable PostgreSQL and local eSpeak. It sent 60 frames, closed the stream and received spoken verification. The log alone cannot prove which exception site caused the original close. No third paid test, no claim of live AWS success.

### Interpreting accuracy

Strict scoring preserves script. In the additional romanised view the three matched Hinglish Transcribe files move from 100% WER to 57.9%. Romanisation does not correct translation or sound-alike words. The original strict scores remain in [summary.json](../../bench/results/summary.json).

The [entity table](../../bench/results/comparison.md#session-extraction) compares each applicable label to the fixed Session output. On the full set, OpenAI preserved 18/28 annotated amounts and 6/8 suffixes in the transcript. Session emitted no matching amount or suffix for those turns. The reference text itself yields 50/184 matching intents, 2/8 suffixes, 0/2 card endings, 0/28 amounts and 7/11 explicit negations or corrections. This is a handler and label-coverage limitation. The clean-text baseline is a diagnostic, not a mathematical upper bound.

## Usage

[Usage log](../../bench/results/usage.json). All totals are conservative estimates, not invoices. No AWS resources, batch jobs, uploaded objects or cloud log groups were created.

- Transcribe reserved 510 seconds for sample, probe and interrupted work plus 15 seconds per live attempt, **540 seconds total**. Completed sample audio is 142.005 seconds. Minimums and interrupted streams explain the difference. Polly remains closed. All 16,803 reserved characters including SSML (12,657 raw) predate the revised 5,000 limit. No additional Polly synthesis. At assumed USD 0.024/min and USD 16/million, AWS is USD 0.484848.
- OpenAI reserved 33,264,214 samples at 24 kHz, **23.10015 of 40 minutes**, and **352 of 5,000 characters** including synthesis instructions. The smoke returned 10.45 seconds of speech. Using [OpenAI pricing](https://developers.openai.com/api/docs/pricing) at USD 0.017/min transcription and an estimated USD 0.015/min speech output gives USD 0.395315. TTS is token billed, so output duration is a proxy. Combined estimate **USD 0.880163**.
- Both providers reserve before sending in per-laptop SQLite transactions and retain historical floors for new checkouts. OpenAI uses only the private demo project file. No provider requests in Actions. Do not reset the ledgers or duplicate this run on another machine.

## Browser

[Stop dispatch samples](02b-barge.json) cover synthetic mic onset to the first scheduled Web Audio source stop, including capture buffering. No acoustic output measurement. [Contact sheet](02b-sheet.jpg) covers seven widths. Each shows idle, connecting, listening during playback, mute, interrupted partial caption, verification, masked input, confirmation, resumed and ended. Run `CAPTURE=1 uv run --frozen python -m scripts.live_check` with the integration prerequisites. CI captures all widths with fake providers and uploads screens-&lt;sha&gt; for 30 days.

## Reproduction and interpretation

- Use the [README](https://github.com/yashkumarvaibhav/bharatvoice/blob/094243f95013ae2ffda81632e108d696b5669626/README.md#live-softphone--simulated-banking) live setup. Browser AudioWorklet captures mono signed PCM16 at 16 kHz in 100 ms frames. The loopback socket checks Origin and Host. It starts a turn above RMS 400 with up to two preceding frames, closes it after nine quiet frames or 30 seconds, and waits for a final. New microphone input during final decoding is dropped. Headphones and a foreground tab are recommended. Echo, background noise, false interruption, accent coverage and human quality remain untested.
- Only allowlisted banking words can appear as partial captions. Final text goes through the fixed Session filter. One detected language per turn plus explicit switches, with mixed scripts or both final codes tagged Hinglish. ASR often transliterates English into Devanagari. Detector output does not establish caller preference. No open-domain secret detector. Never speak sensitive data. Keypad events are separate from PCM. Muting or opening keypad tears down the worklet and disables the track. Server ignores audio during verification and confirmation. Automatic actions cannot confirm. Account ownership, session proofs, cursors and queue delivery stay in the trusted adapter.
- Live browser audio can stop queued sources without a server round trip. Server cancels the synthesis task and closes the response or stock voice subprocess. Already requested cloud synthesis may still incur the full reservation. eSpeak NG uses a process per reply with in-memory PCM, then paced chunks. It is a development fallback. There is no audible-quality equivalence claim with Kajal.
- The locked extra includes faster-whisper 1.2.1, Systran/faster-whisper-small revision `536b0662742c02347bc0e980a01041f333bce120`, CPU int8, four threads, greedy decoding. FFmpeg converts saved clips to mono PCM16. Partial decoding uses the first second and refreshes on long speech. A final re-decodes the full turn. No external ASR or model download during CPU calls.
- Run `.venv/bin/python -m scripts.bench_speech local` with the durable `../logs/evidence-02b/tts-kajal-pcm` directory. Use `--cache` for a different local location and `--out` for a fresh local evidence directory. Existing IDs resume. Review and mask organiser hypotheses before copying to bench/results. Do not commit audio. The [owner script](../../bench/owner/SCRIPT.md) is for 02c. Mode `owner` only calls the laptop provider and prints aggregate scores.
- Run `uv run --frozen python -m scripts.bench_speech score` from the root for the [offline summary](../../bench/results/summary.json). Input references are [test fixtures](../../tests/fixtures/test_cases.jsonl) and [unverified, manually drafted recordings](../../bench/unverified.jsonl). Recordings contain two speakers and noisy stretches. These are speech references, never product sources. Rec1 and Rec3 contain both languages, Rec2 English. No Hindi-only organiser file. Identity answers are masked. Reference and hypothesis masking and omitted fillers can affect scores.
- Text is NFKC case folded. Decimal digits become ASCII, grouping commas are removed, punctuation and symbols become boundaries. Keep letters, marks and numbers. Map individual English and Hindi digit words and join adjacent single digits, preserving leading zeros. Strict scoring leaves scripts separate and does not convert compound numbers. WER uses whitespace tokens and CER uses code points without spaces. Both are total Levenshtein edits divided by total reference units. Language accuracy is exact file label match. Optimistic single-voice results do not predict human performance. The matched subset includes the twelve surviving TC1 requests plus the first available example in each missing group/language cell. It overweights TC1. The full-set table and matched comparison have different denominators.
- Times are monotonic milliseconds with nearest-rank p50/p95 and counts of available observations. Input is paced in 100 ms chunks. Partial starts at replay start and ends on first nonempty provisional text. Final starts at file end, excluding the live silence detector. For the first twelve TC1 streams the sender's end timestamp was used, subsequent streams use scheduled EOF. Original Kajal TTS timings are time to first 3,200-byte read including reservation, not hardware playback. No repeated synthesis. Barge-in belongs to the separate browser replay. Missing timings are null. ASR USD per source minute includes the 15-second minimum for successful streams, excludes probes, TTS and electricity. Overall usage includes all reservations. CPU contention affects latency. No human MOS, live journey completion, INR conversion or end-to-end load claim.

## Borrowed server · development only

All remote commands run in `~/Crypto_Paper_2/aureka/` with [env.sh](../../bench/gpu/env.sh). The isolated environment uses Python 3.12, PyTorch 2.6.0 and openai-whisper 20250625. The server downloaded the large-v3 checkpoint directly and its SHA-256 matched `e5b1a55b89c1367dacf97e3e19bfd829a01529dbfdeefa8caeb59b3f1b81dadb`. On an approved idle GPU only, [start.sh](../../bench/gpu/start.sh) checks utilisation and allocated memory, sets CUDA visibility and runs a detached nice +15 localhost process with a 45 minute timeout and PyTorch allocator limit of 45%. Never run this for a demo.

Use a private `ssh -N -L 127.0.0.1:18763:127.0.0.1:18763 collegeVM-Mudit` tunnel. Set the local AUREKA_TUNNEL_TOKEN from the server's transient mode-0600 token file without displaying it. Run `.venv/bin/python -m scripts.bench_speech gpu` or select `SPEECH=gpu-dev` with the README launcher for development only. Send only approved synthetic speech and organiser recordings. No remote audio files, request logging or transcript persistence. Stop the server by its own server.pid, close the tunnel, unset the token and confirm GPU release. Do not touch other jobs.
