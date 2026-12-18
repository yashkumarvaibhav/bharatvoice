# D5 · AU Voice Assist evaluation

Banking, keypad verification and transfers are SIMULATED. The text evaluation measures answer quality separately from speech. Final text results come from build `094243f` (below). Speech figures come from earlier component and interruption tests.

## Final text run

The private sealed set uses the organiser’s knowledge base. It includes 160 answerable product turns across English, Hindi and Hinglish, plus unsupported and personal requests. The 160 comprise 60 standalone questions, 81 turns in 21 difficult multi-turn calls and 19 answers inside other conversations. An AI judge grades responses and the orchestrator checks flagged cases by hand. Small changes of about ±4 fully correct turns can occur between runs. This is observed variation, not a confidence interval.

| Measure | Result |
|---|---|
| Fully correct answerable turns, out of 160 | **141/160 (88.1 %)** |
| Task success across 21 difficult calls | 12/21 (57.1 %) |
| English · fully correct answerable turns | 47/51 (92.2 %) |
| Hindi · fully correct answerable turns | 47/56 (83.9 %) |
| Hinglish · fully correct answerable turns | 47/53 (88.7 %) |
| Text response latency, p50 | 2.16 s |
| Text response latency, p95 | 5.15 s |
| Turns containing a wrong fact across all graded turns | **0 of 193** |

Build `094243f`, product path (Luna low with Ember fallback, compact retrieval), graded by an AI judge (Meta Muse Ember) with hand checks of every changed or flagged answer. OpenAI timed out on 10 of the 141 calls in this run; those 10 calls were re-run once and their grades replaced (first-pass score 138/160). The latency figures come from the same run, timeouts included; earlier runs of near-identical builds measured p95 4.2–4.7 s. Run-to-run variation is about ±4 answers.

Full credit requires a complete, correct answer including relevant conditions. A difficult call succeeds only if every answerable turn passes. A partial answer can fail without stating a wrong fact. Unsupported requests test whether the assistant declines or escalates appropriately. Personal requests test routing and verification. Text latency excludes microphone capture, recognition and playback.

## Speech and interruptions

[Paired measurements](../bench/results-02d/summary.json) and [test protocol](reports/02d-gnani-speech.md). Word error rate (WER) counts substitutions, deletions and insertions per reference word. First audio measures median time to the first TTS audio chunk.

| Reference | Gnani WER | OpenAI WER | Gnani first audio | OpenAI first audio |
|---|---:|---:|---:|---:|
| English · 1 organiser recording | 11.1% | 6.9% | 0.80 s | 2.18 s |
| Hindi · 7 synthetic clips | 59.2% | 77.6% | 0.76 s | 1.25 s |
| Hinglish · 2 organiser recordings | 10.9% | 17.5% | 0.95 s | 1.48 s |

The organiser references are unverified. The sole English recording has two speakers. Hindi used only 49 reference words synthesised by eSpeak. These samples cannot establish performance across callers, accents or noisy phone lines. Gnani is the default in all three languages, including English where OpenAI made fewer word errors.

In the separate product-path interruption run at `fbeaff2`, audio stopped in **0.10 s median** across 21 mid-reply cuts (100.5–107.4 ms). No banking action ran in **18/18 scenarios**. All three rapid double interruptions produced a final spoken reply. Three responses hit the test writer allowance. The [aggregate harness results](reports/08a-docs.md#product-interruption-results) do not establish browser or carrier latency.

## Cost per connected minute

The [planning case](reports/02d-gnani-speech.md) assumes 20 seconds of caller audio, 30 seconds of agent speech (300 characters) and 10 seconds of other time. Estimated text ₹1.68 plus Gnani speech ₹0.65 gives **₹2.33 per connected minute**, ₹0.33 above the ₹2 target. Speech comprises about ₹0.11 recognition and ₹0.54 synthesis. This projection excludes hosting, carrier fees, taxes and retries. Fallback use and talk time change the bill. No end-to-end production cost was measured.

## Controls and reproducibility

The LLM has no bank API access. [Control tests](../tests/test_control.py) exercise authorisation and confirmation. The [sample audit](reports/d6-audit-trail.md) shows denial before verification, account selection, an authorised read and a queue receipt. It cannot establish correctness across all calls.

Use the [local checks](../README.md#quick-start) for browser and policy regressions and the [public benchmark](reports/07-benchmark.md#reproduction) for an earlier reproducible baseline. Private prompts and individual sealed answers are excluded.

## Industry context

[Kore.ai’s regional bank case study](https://www.kore.ai/customer-stories/major-bank) reports 42.4% voice containment and 85.7% digital containment. A contained call can still have an incomplete answer. Our difficult-call score measures correctness on selected tasks, so it cannot establish a containment advantage.

[Twilio’s latency guide](https://www.twilio.com/en-us/blog/developers/best-practices/guide-core-latency-ai-voice-agents) illustrates roughly 1.1 seconds mouth to ear, including transport and speech. Neither our text percentile nor first TTS chunk covers that interval. A comparable test would time the caller’s last word through audible response on the same call.

## Known failure modes

Earlier hand checks found missed clauses in mixed-language openings, lost subjects after a comparison, unnecessary clarification, omitted totals or qualifiers, and misread relative amounts that could change a fee. Unsupported questions could elicit a nearby fact or a confusing verification prompt. Multi-part calls could also reach the wrong team or transfer too early. These are regression risks from earlier builds. Their final frequency remains unmeasured here.
