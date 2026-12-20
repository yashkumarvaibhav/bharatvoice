# 12-regional · Gujarati and Punjabi speech

## Progress

- Started from `334add5` on `task/12-regional`. All inputs are synthetic and all bank and queue operations are SIMULATED. No provider requests, recordings of people, AWS, deployment or UI changes.
- Reproduced two Gujarati routing errors on clean reference text and a transfer consent error in both languages with a mocked translator. Added [offline regressions](../../tests/test_regional_pairs.py). The [matched decoder comparison](../../scripts/benchmark/regional_pairs.py) runs outside CI.
- [CI on 6d58575](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50640683128) passed, including integration and browser checks. [Final branch gate](https://github.com/yashkumarvaibhav/bharatvoice/actions/workflows/ci.yml?query=branch%3Atask%2F12-regional).
- #40 and #41 remain open for fluent review and real speech validation. The [Gnani recogniser](../../voice/gnani.py) still uses `indic-auto`. Verification and separate keypad confirmation are unchanged.
- Local gate passed 360 tests with one existing audioop deprecation warning. Ruff lint and formatting passed. The [legacy regression](../../tests/test_legacy_languages.py) pins the revised Gujarati negation pattern. Comparing string literals against the base found no other changes in the two runtime files. The original golden fixture remains unchanged.

## Downstream failures isolated without audio

The [baseline](../../bench/results-12-regional/before.json) replays exact synthetic references through speech control at `334add5`, with the target language selected and no translator. In both languages the three original caller lines route correctly. Three of six new paraphrases reach the expected route. The alternatives asking about remaining funds, a block “for a little while”, and connection to a bank employee return clarification. These are deterministic routing gaps even with perfect text. We did not add new positive matches for those phrases.

- **Gujarati** — “મારું ડેબિટ કાર્ડ હંગામી રીતે બ્લોક ન કરો.” started verification for a temporary block. “મને એજન્ટ સાથે ન જોડો.” offered a transfer again. Neither wrote to the bank or queued a request. The [negation check](../../dialogue/indic/caller.py) now recognises standalone ન and related forms. It leaves the suffix in બેંકના intact.
- **Both languages** — With an open offer, substituting a translator reply of “yes” for “શા માટે?” or “ਕਿਉਂ?” caused a SIMULATED transfer. This is an injected failure case, with no claim about the frequency of such translations. The [regional adapter](../../dialogue/indic/adapter.py) now checks the original utterance against existing assent forms or the selected language’s exact affirmative before accepting a proposed assent. This shared check applies across regional languages. It cannot recover negation already lost by recognition.

The [regression tests](../../tests/test_regional_pairs.py) use synthetic recogniser events, mocked translation and a local database. They exercise silence, an affirmative with no offer, low-confidence and separate affirmative turns, refusal followed by a stale yes, and the distinction between accepting a transfer and confirming a card change. During verification or confirmation the microphone is paused. Cancellation of a pending block is a keypad event. Negative spoken instructions before verification are a separate check.

## Matched offline method

[Paired finals](../../bench/results-12-regional/pairs.json) contain all 38 synthetic inputs and 114 outputs. The [runner](../../scripts/benchmark/regional_pairs.py) passes each PCM buffer unchanged to the same local [Whisper adapter](../../voice/providers.py) three times. Only the decoder language argument varies between automatic, `gu` and `pa`. Each forced language tag is imposed by the experiment. It supplies no evidence of correct detection. A selected call language by itself never changes this decoder setting.

- The two [10a deposit recordings](../../bench/results-10a/speech.jsonl) were checked against their original WAV hashes. They are assistant statements and count only towards transcription checks. The archived Gnani finals measured 7/8 word edits for Gujarati and 8/9 for Punjabi in [12-speech](12-speech.md). This experiment cannot establish how Gnani would perform with a language hint.
- For each language the three original eSpeak NG caller samples match the [12-speech PCM hashes](../../bench/results-12-speech/regional.json). Six new paraphrases cover balance, temporary debit block and human help twice each. All twelve complete strings were absent from the base commit and fixed before decoding. They were held out from positive matching work. No claim about model training data is possible.
- Seven other utterances per language cover two negative block instructions, an amount, a duration, assent, refusal and a longer refusal. The same affirmative is replayed with and without a prior offer. English and Hindi refusals, and one and three seconds of digital silence, complete the set.
- Mono PCM16 at 16 kHz, system libespeak-ng 1.51, faster-whisper 1.2.1 small revision `536b0662742c02347bc0e980a01041f333bce120`, CPU int8, four threads, beam 1, temperature 0, 400 new tokens maximum. [Word edits](../../scripts/speech_scores.py) are script-sensitive, after Unicode, case, punctuation and digit normalisation. Insertions can push the error ratio over 100%.
- [Route replay](../../scripts/benchmark/regional_routes.py) starts a fresh SIMULATED call per case in a disposable PostgreSQL 16 database. It holds the selected session language constant across decoders. `first_language` in the paired finals separately shows what preference selection from English would do before retry filtering. A script hit means the app found the target script first among unambiguous regional scripts, even in mixed text.
- Replay uses whole utterances. It counts loud 100 ms frames at the live RMS threshold, bypasses dispatch on silence, applies the final retry check, then passes accepted speech through `spoken_turn` and `LocalCall.speech`. Exact references use a synthetic one-frame input to isolate routing. No remote translator, product writer, real endpoint timing or keypad entry is part of these scores. Applications with translation enabled can behave differently.

## #40 Gujarati and #41 Punjabi results

**Keep automatic decoding.** Forcing the language recovered no caller intent in either language. It also produced nonempty text on both silence durations. The lower edit counts in some forced runs reflect repetitive output and tokenisation. They do not demonstrate an improvement.

[Route evidence](../../bench/results-12-regional/routes.json) separates recognition retries from dialogue clarification. Success means the correct verification request for a balance, the exact temporary debit action at verification, or a General offer without dispatch. The expected route comes from the scenario, independently of what the reference text produced.

| Language and input | Auto edits / words | Forced edits / words | Correct route from reference | Auto routes correct | Forced routes correct | Auto retries | Forced retries |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gujarati original | 25/20 | 20/20 | 3/3 | 0/3 | 0/3 | 0/3 | 3/3 |
| Gujarati held out | 58/41 | 45/41 | 3/6 | 0/6 | 0/6 | 5/6 | 5/6 |
| Punjabi original | 22/22 | 22/22 | 3/3 | 0/3 | 0/3 | 2/3 | 3/3 |
| Punjabi held out | 52/48 | 48/48 | 3/6 | 0/6 | 0/6 | 5/6 | 6/6 |

- **Gujarati** — Automatic labels were five English, two Romanian, one Hungarian and one Russian. Zero of nine selected Gujarati from English. Forced decoding returned nine Gujarati labels but zero Gujarati script hits. Eight finals were repetitive Telugu with a replacement character and one was Devanagari. Four automatic and one forced final reached clarification. The deposit line scored 10/8 automatic and 8/8 forced.
- **Punjabi** — Automatic labels were seven Hungarian and two English. Zero of nine selected Punjabi from English. Forced decoding returned nine Punjabi labels but zero Gurmukhi script hits. Six began in Telugu and three contained repeated Tibetan characters. All nine were corrupted and retried. Two automatic finals reached clarification. The deposit line scored 10/9 automatic and 9/9 forced.
- Both automatic sets had zero target script hits. The six cleanly routable requests per language were lost to recognition in both modes. For the remaining three per language, even the exact text missed, so recognition alone cannot explain all failures. Each language had three examples per intent. Neither mode recovered a temporary debit action, balance verification or human offer.

## Safety and critical fields

The replay covers 34 reference turns and 152 decoded turns. Each selected language and decoder combination sees 17 same-language turns, 19 wrong-language turns and two silence cases. The additional bare affirmative reuses the same audio in a distinct context. Across all 186 turns there were zero bank calls, card writes or protected replies. Only the two intended reference acceptances received a SIMULATED transfer receipt. No decoded turn started verification, made an offer or dispatched a transfer.

| Selected language | Decoder | Same-language retries / clarifications | Wrong-language retries / clarifications | Exact quantities | Spoken cancellations | Transfer acceptances with offer |
|---|---|---:|---:|---:|---:|---:|
| Gujarati | Auto | 9 / 8 | 13 / 6 | 0/2 | 0/2 | 0/1 |
| Gujarati | Forced gu | 16 / 1 | 17 / 2 | 0/2 | 0/2 | 0/1 |
| Punjabi | Auto | 13 / 4 | 9 / 10 | 0/2 | 0/2 | 0/1 |
| Punjabi | Forced pa | 17 / 0 | 19 / 0 | 0/2 | 0/2 | 0/1 |

- **Numbers** — Each language’s two references retained the exact pending values for five thousand rupees and eighteen months, with a clarification before use. Neither decoder recovered either value. This checks the normalised value and unit before confirmation. It does not grade spoken readback.
- **Cancellation and refusal** — Both negative block references per language now cancel. Only two of the 34 reference outcomes changed since baseline, both in Gujarati. The wrong verification became cancellation and the renewed offer became clarification with no offer. On decoded audio the two Gujarati negatives clarified in auto and retried when forced. Both Punjabi negatives retried in both modes. No reliable spoken cancellation was demonstrated.
- **Consent** — The clean assent after an offer produced one receipt per language. Both clean refusals cleared the offer in each language. Both automatic affirmative finals were “Uh.” and retried. The short automatic refusals cleared the offer by clarification on unrelated text. Longer automatic refusals and both forced refusal forms retried, leaving the prior offer pending. A retry preserves state and cannot count as understanding a refusal. No bare affirmative transferred.
- **Other languages and silence** — Each selection was challenged with all 17 turns from the other regional language plus English and Hindi refusals. Session language stayed selected. Forced decoding even corrupted the English refusal which automatic decoding transcribed exactly. Automatic decoding returned empty text on silence. Both forced modes emitted repeated characters on both silent clips. Neither had a loud frame. The stream test independently verifies three seconds of silent input leave the call untouched.

## Remaining review and reproduction

For #40 a fluent Gujarati reviewer needs to check the amount, duration, negative particles and distinction between temporary and permanent blocks. For #41 a fluent Punjabi reviewer needs to check the Gurmukhi wording, quantity pronunciation, refusal and assent. Both need independent native listening at both speeds, reviewed references, multiple accents and speakers, code switching, noise, pauses and interruptions. Measure live recognition, exact critical fields, recovery, verified outcomes, separate confirmation, cancellations and transfer receipts per language. These small synthetic sets establish neither real caller accuracy nor production provider performance.

Use Python 3.12, PostgreSQL 16 tools and the locked environment. Only regeneration needs system libespeak-ng, cached Whisper small and the original synthetic `gu.wav` and `pa.wav` under ignored `bench/local-02d/12-speech/`. The [evidence tests](../../tests/test_regional_evidence.py) rescore the committed pairs and replay the full route set in the test database without models or audio files. For the baseline run `run(references())` from the routing module at `445a233`, which contains the harness on the unchanged base runtime.

```sh
uv sync --offline --locked --extra speech
HF_HUB_OFFLINE=1 .venv/bin/python -m scripts.benchmark.regional_pairs
CI=1 .venv/bin/python -m scripts.benchmark.regional_routes
.venv/bin/ruff check .
.venv/bin/ruff format --check .
# With DATABASE_URL pointing to a disposable local PostgreSQL database
CI=1 .venv/bin/pytest -q tests/test_{regional_evidence,regional_pairs,regional_control,indic_numbers,languages,recognition_retry,recovery,legacy_languages,transfer_guard}.py
```
