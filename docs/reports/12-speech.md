# 12-speech · Offline speech checks

## Progress

- Started on `task/12-speech` from `971dfae`. All bank reads, verification and transfers are SIMULATED. All speech samples are synthetic. No owner recordings, provider requests, AWS operations, deployment or UI changes.
- `3e4096a` added a Hinglish pronunciation hint and local tempo control. [Initial CI passed](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50636153729).
- `dd5aa6d` prestarts an empty Piper process during verification. `aa88d01` separately assessed Gujarati and Punjabi and caught malformed decoder output.
- [CI on bfe915e](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50636833095) passed unit and integration tests but the browser replay timed out before confirmation. Its fake private voice took two arguments and the stream now supplies a third for the prestarted process. Updated the [fake](../../scripts/live_check.py) to accept that argument and keep real voice startup out of the synthetic browser harness. All keypad, mic and bank assertions are unchanged. [Latest branch gate](https://github.com/yashkumarvaibhav/bharatvoice/actions/workflows/ci.yml?query=branch%3Atask%2F12-speech).
- The offline checks demonstrate the pronunciation input, timing and duration changes. The two regional recognition failures remain open. Human listening and real regional task completion remain unmeasured.

## #9 · “Mahine” in FD and EMI replies

The Roman spelling lost its final vowel in the local Hindi phonemiser. In both phrases the pinned Piper phonemiser produced `mˈahaɪn` for `mahine` and `məhˈiːneː` for `महीने`. This comparison varies only the month token in the local input. The [paired results](../../bench/results-12-speech/paired.json) include the complete phoneme strings and PCM digests.

| Synthetic phrase | Public Hinglish TTS input | Local Piper input |
|---|---|---|
| FD | 18 महीने ki FD? | 18 महीने की एफ डी? |
| EMI | Aapki EMI har महीने ₹9,164 hai. | आपकी ई एम आई हर महीने 9164 रुपये है. |

The [hint](../../voice/offline.py) targets a whole word in Hinglish only. The display, selected language, reference text and evidence stay unchanged. The local dictionary also covers “har”. [Mocked provider tests](../../tests/test_gnani.py) check the Gnani locale, spelling, amount, rate, date and fallback input. No fresh Poorvi audio was requested. A listener still needs to confirm the vowel, number readback and naturalness on both public and local voices.

## #18 · Protected time to first audio

[Matched trial rows](../../bench/results-12-speech/paired.json) use the [SIMULATED Control and Session examples](../../scripts/benchmark/voice_samples.py) in each language. They read the ₹9,164 EMI due 9 September 2027 and ₹9,46,213 balance for ending 0001. The same checked text goes to every condition within a language. Each median covers three runs, rotating the order of cold, warm and cold slow. All trials require actual Piper output and reject eSpeak fallback.

| Protected read | Cold first PCM | Warm first PCM | Reduction |
|---|---:|---:|---:|
| English | 2,369.36 ms | 1,193.79 ms | 1,175.57 ms |
| Hindi | 2,257.72 ms | 903.39 ms | 1,354.33 ms |
| Hinglish | 2,138.73 ms | 1,024.06 ms | 1,114.67 ms |

Cold launches a fresh Piper child at the read. Warm starts a fresh child with empty stdin about two seconds before the identical read. This fixed lead models time already spent waiting for verification. It is recorded separately and is never an added delay in the app. The measurement starts immediately before `private_audio` and ends at the first nonempty, level-adjusted mono PCM16 buffer at 16 kHz. It includes any remaining load, pronunciation, inference and conversion. Linux x86_64, Intel i7-8550U, Python 3.12.3, Piper 2023.11.14-2, pinned LJ Speech and Priyamvada medium models. File caches were left alone.

The [first run](../../bench/results-12-speech/overlap.json) overlapped with CPU recognition during English and had wider timing variation. Its cold/warm medians were 5,187/3,492 ms in English, 2,389/1,121 ms in Hindi and 2,310/923 ms in Hinglish. We repeated the entire set after recognition and focused tests finished. Neither run measures the keypad wait, ASR, bank latency, network, browser, device playback, hosted concurrency or end-to-end p95.

The [live stream](../../app/live.py) starts at most one idle child per call for a verification prompt. The [local voice](../../voice/private.py) checks language and speed at use, expires the child after 15 seconds and disposes of unused work on cancellation or disconnect. This trades earlier CPU and memory use for a shorter post-verification wait. Fast entry can leave some startup time, and later reads without a standby process still pay cold startup. No process, text or audio is shared across reads. No private opening, cache or remote fallback. If a failure follows partial playback, the read stops.

[Keypad regressions](../../tests/test_private_voice.py) check empty stdin during verification, ignored microphone frames, one checked reply after proof, language and speed mismatches, expiry, process death, cancellation and disconnect. [Recovery tests](../../tests/test_recovery.py) exercise the separate confirmation requirement. The live app never stores protected audio. Only the offline harness saves these synthetic examples locally.

## #43 · Normal and slow on matched inputs

The original [10b pair](../../bench/results-10b/speech.jsonl) has identical text. The saved Gnani normal output lasted 4.96 s and the provider slow request at 0.85 lasted 4.80 s. The [streaming tempo change](../../voice/tempo.py) at 0.85 on those exact **normal samples** produced 5.8358 s. This holds the generated speech constant. The script verifies the two original WAV hashes before using them.

For slow public Gnani Hinglish the [adapter](../../voice/gnani.py) requests normal speech and adjusts tempo locally with system libsonic0, once per stream. Without that library it retains the prior provider setting and slowdown remains uncertain. Other languages and OpenAI retain their existing speed settings. Protected speech keeps Piper length scale 1.25 or eSpeak NG at 140 words per minute. No listening score follows from longer audio. Duration includes silence and pauses.

| Local Piper sample | Normal duration | Slow duration |
|---|---:|---:|
| English protected read, median | 15.27 s | 17.84 s |
| Hindi protected read, median | 13.50 s | 15.53 s |
| Hinglish protected read, median | 14.23 s | 16.49 s |
| Hinglish FD phrase, one pair | 2.37 s | 2.74 s |
| Hinglish EMI phrase, one pair | 4.98 s | 5.92 s |

## #40–42 · Regional recognition and listening gaps

The [offline replay](../../scripts/benchmark/regional_speech.py) verified the SHA256 of each synthetic [10a recording](../../bench/results-10a/speech.jsonl), rescored the stored Gnani transcript and decoded the WAV locally with faster-whisper 1.2.1 small, CPU int8, beam 1, automatic language selection. Cached model revision `536b0662742c02347bc0e980a01041f333bce120`. These are separate recognisers. The Gnani column uses the earlier adapter label. Each row covers **one** synthetic recurring-deposit sentence. [Results](../../bench/results-12-speech/regional.json) contain references, hypotheses and first-turn regional selection from English.

| Language | 10a Gnani edits / words, label | Local Whisper edits / words, label | Native listening and real task outcomes |
|---|---|---|---|
| Bengali | 2/8, bn | 10/8, hi | Pending |
| Gujarati | 7/8, Hinglish | 10/8, hi | Pending |
| Kannada | 2/8, kn | 9/8, ta | Pending |
| Malayalam | 2/8, ml | 9/8, en | Pending |
| Marathi | 2/8, Hinglish | 8/8, hi | Pending |
| Punjabi | 8/9, Hinglish | 10/9, hi | Pending |
| Tamil | 2/8, ta | 4/8, ta | Pending |
| Telugu | 2/9, te | 9/9, te | Pending |

[Scoring](../../scripts/speech_scores.py) normalises Unicode, case, decimal digits, punctuation and selected digit words. It is script-sensitive. Words for ₹100 can cost multiple edits, and insertions can push WER above 100%. The Telugu hypothesis included a replacement character after repeated syllables. The [retry guard](../../voice/recognition.py) now rejects corrupted finals before even a short reply can reach dialogue. A matching language tag alone cannot establish intelligibility.

For Gujarati and Punjabi we also generated three [synthetic caller requests](../../scripts/benchmark/indic_cases.py) each with local eSpeak NG. We compared the unassisted Whisper decode to the typed regional intent for balance, temporary debit block and transfer. These checks cover the retry filter, regional preference and deterministic canonical intent only. They invoke no translator, verification or bank operation. The original deposit line is an assistant statement and is excluded from the task denominator.

- **#40 Gujarati**. Both recognisers produced Devanagari instead of Gujarati on the saved line. The new caller probes gave 25 edits over 20 words. All three were tagged English. None triggered retry. **0/3** matched the expected regional intent even when evaluated with Gujarati preselected.
- **#41 Punjabi**. Both recognisers produced Devanagari instead of Gurmukhi on the saved line. The new probes gave 22 edits over 22 words. Two Hungarian tags triggered language retries. The English-tagged transfer missed. **0/3** matched with Punjabi preselected.
- Neither set recovered the expected intent through automatic regional selection. [Regression tests](../../tests/test_languages.py) preserve an explicit selection against these ambiguous tags. There is no reliable evidence here for guessing the source language from Devanagari or changing the default provider.

For **#42**, every language still needs a fluent speaker to review the wording and references, listen to public and protected speech at both rates, and check figures, dates, masked digits and action consequences. Collect permitted synthetic-script readings from multiple speakers across accents, noise and interruptions. Score language selection, critical entities, verified balance, separate confirmation, cancellation and transfer per language. The [typed 10a pilot](10a-languages.md) cannot fill those gaps.

## Offline reproduction and checks

Use the local locked speech environment, previously installed Piper assets, system eSpeak NG and libsonic0, the cached Whisper model and a disposable local PostgreSQL database. The ignored directory `bench/local-02d/12-speech/` holds the eight original synthetic 10a WAVs named by language code and the two 10b `hinglish-{normal,slow}.wav` files. Those originals are required for audio replay. A clean checkout can inspect all committed measurements and run the fixture tests without them.

```sh
uv sync --offline --locked --extra speech
HF_HUB_OFFLINE=1 .venv/bin/python -m scripts.benchmark.regional_speech
CI=1 .venv/bin/python -m scripts.benchmark.paired_speech
.venv/bin/ruff check .
.venv/bin/ruff format --check .
CI=1 .venv/bin/pytest -q tests/test_{private_voice,gnani,accessibility,languages,regional_control,indic_numbers,recognition_retry,recovery,stream_lifetimes,waiting,interruption,legacy_languages}.py
```

The [paired harness](../../scripts/benchmark/paired_speech.py) writes synthetic WAVs only to the ignored listening directory. Compare `fd-normal.wav` with `fd-slow.wav`, `emi-normal.wav` with `emi-slow.wav`, and `hinglish-normal.wav` with `hinglish-sonic.wav`. The protected trial names and PCM hashes are in the JSON. This worktree also has an ignored `12-speech-listening.zip` in that directory with 21 synthetic WAVs for review. It includes the eight regional originals and the first cold normal and slow trial for each core language. Repeated Piper synthesis can vary. Local regression result was **424 passed** with PostgreSQL and one existing Python audioop deprecation warning. Both Ruff checks passed.
