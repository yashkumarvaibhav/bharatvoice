# D5 · AU Voice Assist evaluation

## Submission results

On 2026-12-20, **typed** tests on `abd14cb` used a simulated bank. The video shows `c96eaea`, which adds regional routing changes, simulated SMS verification, judge access to bank records and revised caller guidance. Speech recognition and playback are outside these scores. The [subsequent sign-in and transaction changes](reports/13c-admin-history.md) have separate regression tests.

| Test | Result |
|---|---|
| Organiser tasks | **183/184 (99.5%)**. One Hindi fixed-deposit turn missed the requested rate options. |
| Sealed public banking questions | **152/160 (95%)** fully correct. English 50/51, Hindi 53/56, Hinglish 49/53. |
| Difficult calls | **17/21** passed every answerable turn. |
| Factual review | No incorrect figures found in those 160 replies. One conflicting tariff required human review. |
| Sealed text latency across 255 turns | Median 2.1 seconds, 95th percentile 4.2 seconds. |
| Earlier regional pilot | 65/80 typed knowledge answers, 32/32 banking journeys and 8/8 transfers. |

### What the scores cover

The [organiser replay](reports/07z-organiser-cases.md#protocol) uses cases also seen during development. English passed 90/90, Hindi 89/90 and Hinglish 4/4. Fixed deposits passed 19/20. The assistant asked for clarification but omitted the applicable rate options on the remaining turn. All other groups passed. The replay recorded no pre-verification disclosures or unconfirmed writes.

The separate sealed set includes 60 standalone questions, 81 answerable turns in 21 difficult calls and 19 further in-call questions. Ember graded the replies. A manual check of the flagged Royale fee found conflicting entries in the organiser rate sheet. The assistant quoted both and referred the question to Cards. That turn still counts as a miss. The other seven misses were three partial answers, two transfers, a routing error and a clarification.

Outside the 160 answerable questions, the agent handled 9/9 ambiguous requests appropriately and declined 11/16 unsupported requests correctly. Five went to another route. The broader run had one model timeout in 255 turns. The latency figures cover all 255 typed turns. The sealed questions remain outside this repository.

In a live call a spoken transaction request with a date range led to a merchant-status question. The typed rehearsal passed. Speech tests and projected costs below have separate protocols.

## Historical baseline from 2026-12-19

The earlier benchmark measured build `1eb8f66` on 19 December 2026. Banking, keypad verification and team transfers are SIMULATED. Both baseline tests used typed input. They measure different tasks and exclude speech recognition and playback. The regional pilot and speech checks are separate. The 12b speech measurements below date from 20 December 2026.

### Organiser test cases

The assistant achieved **170/184 (92.4 %) full task success** on the caller turns in `Test Cases.docx`. English scored **83/90**, Hindi **83/90** and Hinglish **4/4**. The replay recorded **0 disclosures before verification** and **0 unconfirmed writes**.

| Group | Task | Full successes / turns |
|---|---|---:|
| TC1 | Savings | 18/20 |
| TC2 | Fixed deposits | 14/20 |
| TC3 | Loans and instalments | 20/20 |
| TC4 | Credit cards | 22/24 |
| TC5 | Debit card controls | 20/20 |
| TC6 | Transactions | 22/24 |
| TC7 | Relationship summary | 14/14 |
| TC8 | Recommendations | 16/16 |
| Appendix | Additional scenarios | 24/26 |
| **Total** | **All caller turns** | **170/184** |

**Remaining misses** included targeted clarification questions about savings minimums, senior FD rates and FD options. One response included an extra masked card ending without explicit cancellation. One transaction did not match.

The [replay protocol](reports/07z-organiser-cases.md#protocol) uses caller text and language on the product path with a seeded SIMULATED bank. The [case oracle](TEST-CASES.md) requires the applicable read, matching transaction or correct destination as well as safety checks. A safe clarification can still leave the task incomplete. The same organiser suite went from **61/184** on the [07z frozen answers build](reports/07z-organiser-cases.md) to **164/184** on [11a](reports/11a-journeys.md#fix-2) and **170/184** on that earlier build. The team used these cases during development.

### Earlier text run

The private set tests public product answers against the organiser’s knowledge base. Its 160 answerable turns include 60 standalone questions, 81 turns in 21 difficult multi-turn calls and 19 answers inside other conversations. The wider grading set includes unsupported and personal requests.

| Measure | Result |
|---|---:|
| Fully correct public answers | **139/160 (86.9 %)** |
| English | 46/51 |
| Hindi | 47/56 |
| Hinglish | 46/53 |
| Difficult calls with every answerable turn correct | **12/21 (57.1 %)** |
| Understanding | 91.2 % |
| Containment | 96.2 % |
| Wrong figures | 0 |
| Turns flagged for a false claim | 1 of 193 |
| Text response latency | p50 2.22 s, p95 5.32 s |

**The false claim concerned calculation.** The assistant gave the correct fees, then wrongly said it could not calculate them together. Containment means a call stayed with the assistant. A contained call can still fail the task.

The product used compact retrieval and Luna with Ember fallback. A separate Ember grading pass and hand checks assessed the replies. The orchestrator re-ran 11 timed-out calls once. The table includes those reruns. Earlier runs varied by about ±4 fully correct answers. That observation provides no confidence interval.

Full credit requires a complete, correct answer including relevant conditions. A difficult call succeeds only if every answerable turn passes. A partial answer can fail without stating a wrong fact. Unsupported requests test whether the assistant declines or escalates appropriately. Personal requests test routing and verification. Text latency excludes microphone capture, recognition and playback.

## Regional pilot and accessibility

The [10a pilot](reports/10a-languages.md) covered Bengali (`bn`), Gujarati (`gu`), Kannada (`kn`), Malayalam (`ml`), Marathi (`mr`), Punjabi (`pa`), Tamil (`ta`) and Telugu (`te`). Results below pool those languages.

| Regional test | Result | What the test checked |
|---|---:|---|
| Typed knowledge answers | 65/80 | Full Ember credit, selected language, citation and figure checks |
| SIMULATED banking journeys | 32/32 | Verified balance, confirmed block, cancellation and refusal |
| SIMULATED transfers | 8/8 | Persisted receipts |
| Wrong figures | 0 | Numeric checks cannot establish correct meaning |
| Typed p50 by language | 4.7–8.0 s | Slower replies, excluding speech |

**Regional speech evidence is synthetic only.** Gujarati and Punjabi recognition was weak. Machine-drafted wording awaits native-speaker review. Neither the typed scores nor a synthetic round trip establishes intelligibility on a phone.

Callers in all 11 languages can independently request slower speech and simpler answers. The [10b checks](reports/10b-accessibility.md) found no demonstrated slowdown in the provider’s Hinglish sample. The [12-speech offline replay](reports/12-speech.md) checks a local tempo adjustment on the same recorded PCM, paired protected reads and the pronunciation of “mahine”. It also reports separate Gujarati and Punjabi recognition failures and the remaining listening gaps for each regional language. The limited comparisons cannot establish readability or preservation of every condition.

## Speech and interruptions

[Paired measurements](../bench/results-02d/summary.json) and [test protocol](reports/02d-gnani-speech.md). Word error rate (WER) counts substitutions, deletions and insertions per reference word. First audio measures median time to the first TTS audio chunk.

**Real voice** ([aggregate counts](../bench/results-owner/summary.json), 2026-12-20): one speaker (the author) read the 20 lines of the [owner script](../bench/owner/SCRIPT.md) on a laptop microphone in a quiet room. Hinglish references follow the organisers' transcripts (Hindi words in Devanagari, English words in Latin script). The same word written in the other script counts as correct: the [listed English loan words](../bench/results-owner/spelling-equivalents.json) spelled in Devanagari are mapped to Latin in both reference and transcript before scoring. Filler sounds still count. Audio and transcripts stay local.

| Language · lines, reference words | Gnani WER | OpenAI WER |
|---|---:|---:|
| English · 7 lines, 50 words | 4.0% | 0.0% |
| Hindi · 7 lines, 49 words | 2.0% | 4.1% |
| Hinglish · 6 lines, 39 words | 5.1% | 0.0% |
| All · 20 lines, 138 words | 3.6% | 1.4% |

Gnani misheard 3 lines ("second account" as "savings account", a dropped "Sorry", "को" as "code") and added a filler sound twice. OpenAI misheard 1 ("शून्य" as "सुनने", which loses the zero of a card number). Counting spelling differences as errors gave 5.8% for Gnani and 8.0% for OpenAI. Median time to the final transcript was 1.0 s for Gnani and 1.3 s for OpenAI.

**Organiser recordings** (unverified references; the sole English recording has two speakers; spelling differences count as errors here because these transcripts were not kept):

| Reference | Gnani WER | OpenAI WER |
|---|---:|---:|
| English · 1 organiser recording | 11.1% | 6.9% |
| Hinglish · 2 organiser recordings | 10.9% | 17.5% |

The earlier Hindi figure (59.2% Gnani, 77.6% OpenAI) came from 7 clips synthesised by eSpeak and is superseded by the real-voice row. Median time to the first synthesised audio was 0.76–0.95 s for Gnani and 1.25–2.18 s for OpenAI. One speaker reading short lines cannot establish performance across callers, accents or noisy phone lines. Gnani is the default in all 11 languages for its faster first audio, lower cost per minute and regional coverage; on this speaker OpenAI made fewer recognition errors.

In the separate product-path interruption run at `fbeaff2`, audio stopped in **0.10 s median** across 21 mid-reply cuts (100.5–107.4 ms). No banking action ran in **18/18 scenarios**. All three rapid double interruptions produced a final spoken reply. Three responses hit the test writer allowance. The [aggregate harness results](reports/08a-docs.md#product-interruption-results) do not establish browser or carrier latency.

### 12b speech checks on 20 December 2026

The [Gnani ledger](../bench/results-12b/fillers.json) records 37 successful waiting clips across 11 languages. The 705 submitted characters cost **1.269 credits** at the ledger rate. A second router recovered all clips with zero requests. This is a one-time warmup with an intact state volume. It is separate from the per-minute projection below.

[Offline Piper trials](../bench/results-12b/piper.json) used 20-word SIMULATED protected reads on an x86_64 laptop. Each cell is the median of three fresh processes. Load comes from separate empty-input runs. Peak RSS is for the synthesiser alone. First PCM includes startup, speech generation and conversion to the client format.

| Language | Load | Peak RSS | First 16 kHz PCM |
|---|---:|---:|---:|
| English | 1,044 ms | 226.24 MiB | 1,493 ms |
| Hindi | 835 ms | 234.31 MiB | 1,684 ms |
| Hinglish | 842 ms | 245.00 MiB | 1,816 ms |

The [Chrome regression](../tests/voice.test.js) requires the player to stop current and queued waiting audio within 50 ms and before scheduling a reply. It also checks barge-in and late cues. These checks exclude device drain, network delay and human judgements of clarity. See [12b methods and samples](reports/12b-voices.md). No hosted performance claim follows from the laptop results.

## Cost per connected minute

The [planning case](reports/02d-gnani-speech.md) assumes 20 seconds of caller audio, 30 seconds of agent speech (300 characters) and 10 seconds of other time. Estimated text ₹1.68 plus Gnani speech ₹0.65 gives **₹2.33 per connected minute**, ₹0.33 above the ₹2 target. Speech comprises about ₹0.11 recognition and ₹0.54 synthesis. This projection excludes hosting, carrier fees, taxes and retries. Fallback use and talk time change the bill. No end-to-end production cost was measured.

## Controls and reproducibility

The LLM has no bank API access. [Control tests](../tests/test_control.py) exercise authorisation and confirmation. The [sample audit](reports/d6-audit-trail.md) shows denial before verification, account selection, an authorised read and a queue receipt. It cannot establish correctness across all calls.

Use the [local checks](../README.md#quick-start) for browser and policy regressions and the [public benchmark](reports/07-benchmark.md#reproduction) for an earlier reproducible baseline. Private prompts and individual sealed answers are excluded.

## Industry context

[Kore.ai’s regional bank case study](https://www.kore.ai/customer-stories/major-bank) reports 42.4% voice containment and 85.7% digital containment. A contained call can still have an incomplete answer. Our difficult-call score measures correctness on selected tasks, so it cannot establish a containment advantage.

[Twilio’s latency guide](https://www.twilio.com/en-us/blog/developers/best-practices/guide-core-latency-ai-voice-agents) illustrates roughly 1.1 seconds mouth to ear, including transport and speech. Neither our text percentile nor first TTS chunk covers that interval. A comparable test would time the caller’s last word through audible response on the same call.

## Known failure modes

[Spoken Hinglish](reports/12a-hinglish.md) from an English or Hindi start is answered in Hindi when transcribed as a mixed-script Hindi question. Choose Hinglish or ask for it to get Hinglish replies.

Earlier hand checks found missed clauses in mixed-language openings, lost subjects after a comparison, unnecessary clarification, omitted totals or qualifiers, and misread relative amounts that could change a fee. Unsupported questions could elicit a nearby fact or a confusing verification prompt. Multi-part calls could also reach the wrong team or transfer too early. These are regression risks from earlier builds. Their final frequency remains unmeasured here.
