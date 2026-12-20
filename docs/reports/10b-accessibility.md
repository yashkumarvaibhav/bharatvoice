# 10b · Accessibility on request · SIMULATED banking

## Progress

- Started from main `53103c9` on `task/10b-accessibility`. Added call-scoped speech rate, writer guidance and append-only preference events in separate commits.
- Offline regression tests cover all 11 languages. Regional cues and acknowledgements are machine-drafted and await native review. No UI changes.
- Free gates passed on [45cb9db](https://github.com/yashkumarvaibhav/bharatvoice/commit/45cb9db) before the paid checks. [CI 50346782603](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50346782603) passed integration, live playback and the demo. Local results were 1,957 pytest passes with PostgreSQL and pgvector, both Ruff checks and seven Node tests. The interruption harness missed the next reply on one intermediate run and passed in isolation and on the full rerun.

## Behaviour

Use a standalone request such as “please speak slowly”, “थोड़ा धीरे बोलिए” or “slow karke bolo”. “Normal speed” restores the default. “Simple words please”, “सरल भाषा में बताइए” and “aasaan bhasha mein samjhao” request simpler answers. “Normal” restores the original writing style. Each setting persists independently. See the [cue lists](../../dialogue/accessibility.py).

Slow playback uses [Gnani Timbre](https://docs.gnani.ai/api/TTS/tts-websocket) speed 0.8 for v3 and 0.85 for the Hinglish v2.5 voice. The [OpenAI fallback](https://platform.openai.com/docs/api-reference/audio/createSpeech) uses the same multipliers. The 10b local voice used 140 words per minute in slow mode. [12b](12b-voices.md) sets Piper length scale to 1.25 and retains the earlier setting for eSpeak NG fallback. Slow mode skips normal-speed waiting clips, cached audio and speculative opening playback.

Simple mode adds a system instruction to the public writer, including backup workers, and guides translation of cited regional replies. Fixed templates, evidence checks and policy are unchanged. The instruction cannot guarantee a model preserves every condition. The call audit records both flags after each request, without caller text. No preference event means both defaults.

## Default regression checks

The [53103c9 golden fixture](../../tests/fixtures/default_53103c9.json) came from running `accessibility_baseline()` from the updated legacy test in a clean archive of main. It checks rendered compact and whole prompts, system strings, fixed replies and regional literals. The earlier bb31a13 test still runs. The first local suite caught the expected file freeze failure. Only the two source hashes for `dialogue/cache_writer.py` and `dialogue/writer.py` changed in the [public manifest](../../tests/fixtures/public_094243f.json). Both rendered prompt hashes and the assertion are unchanged. A later check caught a separate normal-speed public cache path, now covered by a [regression test](../../tests/test_accessibility.py).

[Offline results](../../bench/results-10b/parity.json) compare 186 organiser attempts, 49 holdout 1 attempts and 36 holdout 2 attempts with `53103c9`. All 271 matched. The 18 differences printed by the organiser runner against its older 11a recording also occurred on main. The [reviewed routing comparison](../../bench/results-11a/fix2/routes.json) against `094243f` matched byte for byte over 692 turns, including eight existing differences and zero new ones.

To reproduce, run `python -m scripts.benchmark.organiser_cases --fix2 PARTITION --replay NEW_PATH` separately for organiser, holdout1 and holdout2 on each revision. Compare the ordered list of [id, attempt, steps, reply] arrays with timing excluded. Hash UTF-8 JSON with sorted keys, default separators and ensure_ascii=False. Compare stdout from `python -m scripts.benchmark.routes_11a` to the reviewed file. These checks establish parity on the recorded inputs. They cannot guarantee identical output from separate live model runs.

## Paid comparisons

[Ten typed calls](../../bench/results-10b/typed.jsonl) used the compact Luna writer, five fresh simple calls paired with five fresh normal controls. Each pair asked the same question in the same language, simple first. I compared each answer with the normal reply and cited passages. All five preserve the requested range, units after conversion and conditions. **Four of five preserve literal figures.** The Hindi maximum used another published unit. This fails a strict same-figures check even though the term is equal.

| Language | Normal | Simple | Condition and source check |
|---|---|---|---|
| English | 12 to 60 months | 12 months to 60 months | Standard AU Personal Loan repayment range, assets-p9 in both |
| Hindi | 12 months to 5 years | 12 to 60 months | Same loan term, 5 × 12 = 60 months. Normal cites assets-p31, simple cites assets-p9 |
| Hinglish | Minimum 12 months, maximum 60 months | 12 to 60 months | Same repayment bounds, assets-p9 in both |
| Bengali | 7 days to 10 years | 7 days to 10 years | Flexible FD term retained, casa-p948 in both |
| Tamil | 7 days to 10 years | 7 days to 10 years | Flexible FD term retained, casa-p948 in both |

These are separate model generations. A simple answer cannot see the hypothetical normal generation. Some answers remained very similar, including the English word “tenure”. The check covers two term questions and does not establish broader readability, fee exceptions or native fluency. No paid rerolls. The initial runner setup stopped on a seed shape error before any typed attempt or reservation. The corrected [runner](../../scripts/benchmark/accessibility.py) uses the single seeded entry.

OpenAI charged **USD 0.008369835** in the local ledger against USD 0.03. All 18 writer and translation requests had usage receipts. Unsettled reservations were USD 0. No Meta or AWS calls.

## Listening files

[Speech records](../../bench/results-10b/speech.jsonl) include the synthetic text, duration, SHA-256 and charge for each file. The six files are local under `bench/local-02d/10b/`, excluded from git. Verified each hash and mono PCM16 16 kHz header. The same text was used within each pair.

| Voice | Normal file and seconds | Slow file and seconds |
|---|---|---|
| English | en-normal.wav · 4.88 | en-slow.wav · 5.60 |
| Hindi | hi-normal.wav · 5.76 | hi-slow.wav · 6.56 |
| Hinglish | hinglish-normal.wav · 4.96 | hinglish-slow.wav · 4.80 |

**Hinglish did not demonstrate a slowdown.** The provider accepted the requested 0.85 setting, but the returned sample was 0.16 seconds shorter. These are original outputs from one attempt per setting. Duration includes pauses and does not measure intelligibility. No human listening verdict. All six reservations settled at **0.9108 Gnani credits** against 20. Both spend figures are ledger estimates, not invoices.

The one-shot runner accepts `typed --paid` with BV_KB_DSN pointing at the approved local index, or `speech --paid` with the Gnani environment credential. It uses the demo project, a disposable bank, a persistent three-cent ledger and a separate 20-credit speech allowance. Preserve ledgers and results. This step's paid runs are complete.
