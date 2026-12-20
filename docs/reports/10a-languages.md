# 10a · Eight additional languages · SIMULATED banking

## Progress

- Started on `task/10a-languages` from `bb31a13`. English, Hindi and Hinglish remain on the original path. Regional copy is machine-drafted without native-speaker review.
- The speech router, language selection, number checks, regional renderers, control tests and existing softphone labels landed in six separate commits. A follow-up corrected frequency parsing, Bengali imperatives and translated action guards.
- Early CI identified two issues. The golden test included obsolete registry tags and used a Python-version-dependent f-string representation. It now compares fixed strings, f-string structure and rendered outputs. Docker's copy allowlist now includes the regional package.

### Fix 1

Automatic Marathi selection now requires both an `mr` tag and Marathi words on the first nonempty turn. A tag alone leaves Hindi, Hinglish or English in place. The [control tests](../../tests/test_regional_control.py) cover eight Hindi and six Marathi openings, including the Hindi word “मामला” that contains “मला”. [Selection tests](../../tests/test_languages.py) cover explicit requests in three languages, later tags and the other seven scripts.

The [SIMULATED contact sheet](10a-sheet.jpg) shows Marathi and Hindi acknowledgements at 1440 × 900 and 390 × 844. The mobile captures include the timeline below the fold. Local PNGs are in `docs/reports/10a-screens/`. Offline replay matched the three [baseline digests](../../bench/results-10a/parity.json) across 271 attempts. Routing matched the reviewed 692-turn comparison against `094243f` byte for byte. No live providers were used for this fix.

## Scope and safety

The [registry](../../app/languages.py) supplies 11 call modes. Speech uses [Prisma](https://docs.gnani.ai/api/STT/stt-websocket) automatic detection and [Timbre v3](https://docs.gnani.ai/api/TTS/available-voices) Shruthi for each new language. Devanagari alone is ambiguous. Without a speech tag, callers can explicitly request Marathi on any turn. Unsupported speech gets an English/Hindi offer. The original speech fallback remains per turn. The eight regional modes still use local eSpeak NG for protected audio. [12b](12b-voices.md) adds Piper for the three core modes.

Common personal requests use local rules. Otherwise Luna translates a filtered request to the existing English planner vocabulary. The same product writer, evidence packer, tariff executor, ownership checks and verification and confirmation path remain in charge. The [adapter](../../dialogue/indic/adapter.py) suppresses intermediate English speech. Public replies either use the [regional catalogue](../../dialogue/indic/catalogue.py) with the existing claim bundles or a checked translation of a cited reply. Cited numbers are checked again and a changed ordered digit sequence rejects a translation. Bank results are rendered locally. Neither proof nor keypad input is an argument to a model. A spoken “yes” can resolve a numerical clarification, never a card confirmation.

The policy, verifier, bank, planner, recommendation selector and existing EN/HI/Hinglish wording files are unchanged. LocalCall and queue adaptation cover language selection, rendering, handoff and audit metadata. The PostgreSQL audit check admits the new codes. Of the public hash manifest entries only `dialogue/answers.py` changed, to import the shared Language type. Both prompt hashes stayed fixed.

The only new fixed UI labels are the call timeline names **Bengali, Gujarati, Kannada, Malayalam, Marathi, Punjabi, Tamil, Telugu** via the browser’s English language names and **Language selected** for a language acknowledgement. The existing fallback greeting is reused where needed. The prompt language attribute follows the returned code. No new buttons or layout changes.

## Regression evidence

[Replay digests](../../bench/results-10a/parity.json) use ordered arrays of `[id, attempt, steps, reply]` with sorted JSON keys, excluding timing. Both revisions ran the same free replay. Organiser 186/186, holdout 1 49/49, holdout 2 36/36 unchanged against bb31a13. The underlying replay still lists the inherited TC4.06-hi and 17 TC8 differences against the older 11a recording. [Routing](../../bench/results-11a/fix2/routes.json) was byte-identical over 692 turns against 094243f, with eight reviewed differences and zero new ones. These are regression checks, not accuracy estimates.

The [golden test](../../tests/test_legacy_languages.py) was generated against a git archive of bb31a13. It checks rendered whole and compact messages, planner and system prompt bytes, fixed reply literals and formatted templates, plus rendered action, retry, waiting and recommendation text. [Number tests](../../tests/test_indic_numbers.py) include 16 cases per language. The [control suite](../../tests/test_regional_control.py) includes stale confirmation and a switch to English after account selection is offered.

## Typed and synthetic evidence

[Runtime d901a28](https://github.com/yashkumarvaibhav/bharatvoice/commit/d901a28) passed [CI 50330684936](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/50330684936) before any paid call. Local checks passed with 1,846 pytest tests including pgvector, both Ruff checks and seven Node tests.

The [pilot](../../bench/results-10a/pilot.jsonl) asked whether AU Personal Loan requires collateral. Eight turns cost USD 0.013272930, mean USD 0.00165911625 including retained reservations. Four of eight received full Ember grades. Pilot turns are separate from the KB rates below.

| Pilot | bn | gu | kn | ml | mr | pa | ta | te |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| OpenAI USD | 0.000849550 | 0.000864325 | 0.000917875 | 0.000850350 | 0.004425125 | 0.000701285 | 0.000234120 | 0.004430300 |

[Journey records](../../bench/results-10a/journeys.jsonl) contain 32/32 deterministic banking passes, plus 8/8 transfers with persisted receipts. Each language used four separate calls to cover all requested outcomes. The balance required verification, selection and the workbook value ₹9,46,213 for ending 0001. The temporary block for 3257 had a separate confirmation with masked read-back, one write, a TEMPORARY state and a checked SIMULATED success. Cancelling at that prompt left no write and no success. The other-person request was refused without a bank call. The [checks](../../scripts/benchmark/indic_journeys.py) also test language and lack of disclosure before verification. These paths were scored in code, never by sending bank records to the judge.

[Public responses](../../bench/results-10a/public.jsonl) · [Meta Ember judgments](../../bench/results-10a/judge.jsonl) · [Synthetic speech](../../bench/results-10a/speech.jsonl) · [Summary](../../bench/results-10a/summary.json)

The table requires full Ember credit, the right session language, at least one citation and no unsupported figure. Cost columns include pilot and journeys. OpenAI includes translation, writer and recovery. Ember covers pilot and main KB only. Times cover the 10 main KB turns per language. With that sample size, p95 is the slowest observation.

| Language | KB full | Unmatched figures in digits | p50 / p95 ms | Synthetic WER | OpenAI USD | Ember USD | Gnani credits |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bengali (bn) | 7/10 | 0 | 7880.72 / 15692.79 | 25.0% | 0.01218623 | 0.002160410 | 0.125578 |
| Gujarati (gu) | 6/10 | 0 | 8012.83 / 13035.92 | 87.5% | 0.00682355 | 0.002272852 | 0.105556 |
| Kannada (kn) | 9/10 | 0 | 5760.53 / 9757.15 | 25.0% | 0.00946459 | 0.001713950 | 0.124400 |
| Malayalam (ml) | 8/10 | 0 | 4722.07 / 9482.92 | 25.0% | 0.00823024 | 0.001988210 | 0.133756 |
| Marathi (mr) | 8/10 | 0 | 4840.25 / 7796.0 | 25.0% | 0.00748164 | 0.002282210 | 0.113089 |
| Punjabi (pa) | 7/10 | 0 | 6977.92 / 11238.29 | 88.9% | 0.00367026 | 0.002009770 | 0.116311 |
| Tamil (ta) | 10/10 | 0 | 5229.86 / 13373.94 | 25.0% | 0.00309605 | 0.001728860 | 0.132889 |
| Telugu (te) | 10/10 | 0 | 5608.96 / 9854.34 | 22.2% | 0.00744951 | 0.001765820 | 0.141800 |

**65/80 KB answers passed.** Ember graded 65 full, 7 partial, 4 irrelevant, 4 false fact and 0 wrong condition. No attempt was excluded for budget. The digit check found no unmatched figures across 44 KB responses with digits. The separate native word check flagged an indefinite article as the number one in ml-kb04 and pa-kb04. Both say “a home loan” and omit the specific product name. Those flags stay in the raw evidence. Neither answer received a full pass.

Including the pilot and all journeys, OpenAI accounted for **USD 0.058402075 of 0.12**. This includes 12 calls without receipts at **USD 0.019838600** in maximum reservations. Meta accounted for **USD 0.015922082 of 0.06**. Gnani accounted for **0.993377780 of 300 credits**. The runner resumed at the next unattempted ID, preserving the cost of previous attempts. No failure was replaced with a retry.

## What failed

Ten of the 15 missed KB answers returned a clarification or a fallback. Seven of those had recorded translation timeouts. All four `false_fact` verdicts were on “cannot confirm” replies for facts the judge found published. Five cited answers missed the precise loan name. The Punjabi pilot triggered a SIMULATED Loans receipt on a public collateral question. This is an unwanted transfer. The measurements support a regional pilot, with no claim of native fluency or equal answer quality.

The 32 separate offline adversarial cases check spoken assent during confirmation, stale replay after success, expiry and failure in all eight languages. The only write allowed by those tests is the original keypad-confirmed operation. [Tests](../../tests/test_regional_control.py).

## Failures and flags

Each ID below includes the language. The first column marks pilots separately. Unchanged Ember grades are shown alongside an English gloss. “Cannot confirm” is the app’s fallback and can reflect a translation or provider failure even when the KB contains the answer. Every request lacking a receipt counts at its maximum reservation.

| ID | English question gloss | Ember | Reply or issue in English | Technical flags |
|---|---|---|---|---|
| gu-pilot | Does a personal loan need collateral? | partial | Asked which product or service was meant. | embedding without a receipt, no citation |
| mr-pilot | Does a personal loan need collateral? | irrelevant | Asked which product or service was meant. | writer-gpt-6-luna without a receipt, grounding error, no citation |
| pa-pilot | Does a personal loan need collateral? | irrelevant | Reported a team receipt and identity check instead of answering. | no citation |
| te-pilot | Does a personal loan need collateral? | irrelevant | Asked which product or service was meant. | writer-gpt-6-luna without a receipt, grounding error, no citation |
| ml-kb01 | Recommend a monthly savings product. | irrelevant | Asked which product or service was meant. | writer-gpt-6-luna without a receipt, no citation |
| gu-kb02 | Recommend an environmentally friendly deposit. | partial | Could not confirm from published information. | regional_request without a receipt, regional_request TimeoutError, no citation |
| bn-kb03 | Recommend extra funding on an existing home loan. | false_fact | Could not confirm from published information. | regional_answer without a receipt, regional_answer TimeoutError, no citation |
| gu-kb03 | Recommend extra funding on an existing home loan. | partial | Describes additional funding on existing home loan for extra liquidity but does not name the recommended Home Top-Up Loan product. | — |
| mr-kb03 | Recommend extra funding on an existing home loan. | partial | Could not confirm from published information. | regional_answer error, no citation |
| pa-kb03 | Recommend extra funding on an existing home loan. | false_fact | Could not confirm from published information. | regional_answer without a receipt, regional_answer TimeoutError, no citation |
| bn-kb04 | Which loan is for repairs to an existing house? | irrelevant | Could not confirm from published information. | regional_answer without a receipt, regional_answer TimeoutError, no citation |
| gu-kb04 | Which loan is for repairs to an existing house? | partial | Gujarati reply correctly mentions renovation/improvement use, but does not specifically recommend the Home Improvement Loan for repair of an existing house. | — |
| ml-kb04 | Which loan is for repairs to an existing house? | partial | Reply suggests generic home loan for renovation/repair but does not name the required Home Improvement Loan product. | word flagged as 1 |
| mr-kb04 | Which loan is for repairs to an existing house? | partial | Recommends AU Home Loan for renovation or improvement but does not name the required Home Improvement Loan for repairing an existing home. | — |
| pa-kb04 | Which loan is for repairs to an existing house? | partial | Correctly links home loan to repair but omits the specific required loan variant name. | word flagged as 1 |
| gu-kb05 | Shortest and longest FD terms? | irrelevant | Could not confirm from published information. | regional_request without a receipt, regional_request TimeoutError, no citation |
| pa-kb07 | Can Digital Savings use video KYC? | false_fact | Could not confirm from published information. | regional_request without a receipt, regional_request TimeoutError, no citation |
| bn-kb08 | What is the basis of FD overdraft interest? | false_fact | Could not confirm from published information. | regional_answer without a receipt, regional_answer TimeoutError, no citation |
| kn-kb09 | What is the credit card late fee? | irrelevant | Asked which product or service was meant. | writer-gpt-6-luna without a receipt, grounding error, no citation |

## Synthetic round trip and listening notes

Owner listening files are local in `bench/local-02d/10a/{bn,gu,kn,ml,mr,pa,ta,te}.wav` and `10a-listening.zip` in the same directory, excluded from git. The JSONL has the SHA-256 of each mono 16 kHz PCM16 WAV, its duration, text, recognition and costs. The reference is a short AU Recurring Deposit answer about regular monthly saving starting at ₹100, grounded in casa-p951, casa-p953 and casa-p956. Each recording went directly from Timbre v3 to Prisma v3 in real time. No human caller or listener rating was involved.

The script-sensitive [02b normaliser](../../scripts/speech_scores.py) folds digit variants and removes punctuation. It does not treat all native number words and currency words as equivalent to ₹100. WER counts substitutions, insertions and deletions divided by reference words. The reported language is the app adapter result, which can include fallback text detection, not a raw provider trace. All eight samples have at least one word error.

| Mode | Edits / words | Returned tag | English gloss of the mismatch |
|---|---:|---|---|
| bn | 2/8 | bn | The recogniser expanded the digit amount to “one hundred” and a currency word. |
| gu | 7/8 | hinglish | The monthly-savings phrase came back in Devanagari with Hindi words for a hundred rupees. Wrong tag and script. |
| kn | 2/8 | kn | The amount came back as “one hundred rupees” in words. |
| ml | 2/8 | ml | The amount came back as “one hundred rupees” in words. |
| mr | 2/8 | hinglish | Marathi “hundred” was followed by the brand RuPay. The returned tag would miss a Marathi start. |
| pa | 8/9 | hinglish | The monthly-savings phrase came back in Devanagari with Hindi number words. Wrong tag and script. |
| ta | 2/8 | ta | Tamil “hundred” was followed by the brand RuPay. |
| te | 2/9 | te | The amount came back as “one hundred rupees” in words. |

The recordings test one voice on one synthetic phrase each. They do not establish reliable first-turn detection. An explicit language request can override the initial choice. The stock local voice for protected speech was smoke-tested for nonempty PCM only, without a native-speaker listening test.

## Reproduction and interpretation

- Run `make test` with a disposable PostgreSQL 16 database and pgvector in `DATABASE_URL`. Run `npm test` after the locked npm install. CI also exercises integration, live playback and the disposable HTTPS demo.
- Run `python -m scripts.benchmark.routes_11a` and compare stdout byte for byte to `bench/results-11a/fix2/routes.json`. Use only the documented validation inputs. For each of `organiser`, `holdout1` and `holdout2`, run `python -m scripts.benchmark.organiser_cases --fix2 PARTITION --replay NEW_PATH` at bb31a13 and the candidate. Compare the projection above. No paid requests or private testing files are needed.
- The [typed caller questions](../../scripts/benchmark/indic_public.py) are original paraphrases of public passages. The [banking cases](../../scripts/benchmark/indic_cases.py) are synthetic. The [runner](../../scripts/benchmark/languages.py) uses `LocalCall.step`, the production compact writer, a disposable seeded PostgreSQL instance and the local approved KB index in `BV_KB_DSN`. The demo OpenAI project is used without a Meta fallback writer. The separate Ember judge uses the owner's environment credential. The command is `python -m scripts.benchmark.languages STAGE --paid --max-usd CAP`. Pilot, public and journeys share 0.12, judge has 0.06, and speech uses 0 plus a 300-credit sublimit in the shared speech ledger. Stage output resumes by ID. Keep the ledgers in place. Do not run a fresh paid evaluation without a new allowance.
- Reservations are checked at their upper bound before each request. Completed responses settle to metered token usage or speech units. An attempt without a receipt retains its upper bound. Figures are ledger estimates, not invoices. [Offline reconciliation](../../scripts/benchmark/language_summary.py) uses only committed evidence. Run `python -m scripts.benchmark.language_summary` without credentials.
- The deterministic figure check is necessary but insufficient. It checks supported numeric tokens, including percentages, against individual cited rows. It cannot establish that the speaker used the right product, column, conditions, units or interpretation. Ember is fallible. A typed response latency is wall time to the final text, excluding keypad time, judging, ASR, audio and network transit from a phone. Percentiles are nearest rank. One synthetic utterance per language gives no estimate of human accent, noise, comprehension or conversational reliability.
- Only organiser and synthetic data were used. No AWS, deployment, main push, private evaluation sets or native-speaker review.
