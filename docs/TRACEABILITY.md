# Requirement coverage

The [submission evaluation](EVALUATION.md#submission-results) covers D5 on `abd14cb`. The [walkthrough](video/SCRIPT.md) shows the hosted application on `c96eaea`. The [15-slide presentation](../deck/AU-Voice-Assist.pptx) covers D8. Earlier reports describe the builds they tested.

[13c SIMULATED sign-in and last five transactions](reports/13c-admin-history.md) covers T2, T4–T5, M2–M4, G2/G4 and TC6 with [session checks](../tests/test_demo.py), [Chrome](../scripts/records_check.js), [empty mobile and desktop screens](reports/13c-sheet.jpg) and [verified multilingual history](../tests/test_recent.py).

[13a SIMULATED SMS](reports/13a-otp.md) covers T5, M3, M7, J2–J3 and G1–G2/G4. See [call and customer binding, expiry, replay, lockout and audit checks](../tests/test_otp.py), [live keypad checks](../scripts/live_check.js), [HTTPS cancellation and hang-up checks](../scripts/demo_check.js) and the [390 and 1440 px contact sheet](reports/13a-sheet.jpg).
[13b judge access and video rehearsals](reports/13b-wording-admin.md) covers T2–T5, M2–M6, J2–J3, G1–G2, D2–D3 and TC1–TC3/TC5–TC6 in part with [conditional SIMULATED viewer tests](../tests/test_demo.py), [guest routing](../tests/test_caller.py), [HTTPS checks](../scripts/demo_check.sh), [Chrome captures](reports/13b-sheet.jpg), [typed pre-test](../scripts/video/pretest.py) and [recording script](video/SCRIPT-v2.md). Hosted recording remains open.

[12-regional-text](reports/12-regional-text.md) covers T2, T5–T6, M2–M3, M5, G4–G5 and D5 in part with [saved Gujarati and Punjabi routes](../tests/test_regional_evidence.py) and [SIMULATED paraphrase, negation, wrong-intent, keypad and transfer consent checks](../tests/test_regional_text.py). Five clean references changed. Ambiguous Gujarati dues still clarify. Speech evidence is unchanged.

[12-regional](reports/12-regional.md) covers T1–T2, T5–T6, M2–M3, M5, E1, G4–G5 and D5 in part with [paired synthetic decoding](../bench/results-12-regional/pairs.json), [replay of the saved finals](../tests/test_regional_evidence.py) and [SIMULATED refusal, consent and keypad regressions](../tests/test_regional_pairs.py). Gujarati and Punjabi listening and real task completion remain open.

[12-speech](reports/12-speech.md) covers T1, T5, M1, M3–M4, TC2–TC3, G1–G2, E1–E2 and D5 with [local protected reads and keypad checks](../tests/test_private_voice.py), [public speech controls](../tests/test_gnani.py), [matched trials](../bench/results-12-speech/paired.json) and [synthetic regional recognition](../bench/results-12-speech/regional.json). Native listening and real regional task outcomes remain open.

[12-accuracy](reports/12-accuracy.md) covers T2–T3, T5–T6, M2–M3, M6, TC1–TC2, TC8, G1/G3/G5 and E2/D5 with [SIMULATED clarification, fee and recovery tests](../tests/test_accuracy.py), [offline replay](../scripts/benchmark/accuracy.py) and [normal, simple, regional and retry evidence](reports/12-accuracy-replay.json). Independent semantic and speech evaluation remain open.

[12-recovery](reports/12-recovery.md) covers T1–T2, T5–T6, M1–M5, J2–J3 and G2/G4/G5 with [synthetic speech, refusal, consent and keypad replays](../tests/test_recovery.py), [recognition retries](../tests/test_recognition_retry.py), [SIMULATED account checks](../tests/test_caller.py) and [banking regressions](../tests/test_banking.py). Real microphone capture remains unverified.

[12-banking](reports/12-banking.md) covers T4–T6, M2–M6, G4, TC4.07, MTC.02 and TC6.04 with [SIMULATED cancellation, confirmation replay, seeded transaction checks and Accounts handoff](../tests/test_banking.py), [before and after traces](reports/12-banking-replay.json) and [calendar and cancellation checks](../tests/test_organiser_cases.py).

[12d expanded SIMULATED records](reports/12d-caller.md#expanded-records) covers T4–T5, M4–M6, TC1–TC7 and G1/G4 with [masked snapshots](../bank/records.py), [authenticated routes](../app/admin.py), [full workbook reconciliation and duplicate test](../tests/test_records.py), [Chrome filters, switching and stale data](../scripts/records_check.js) and [360/1280 captures](reports/12d-sheet.jpg).

[12d Fix 1](reports/12d-caller.md#fix-1--verified-balance-follow-ups) covers M2–M4, J2, TC1 and G4 with [live-adapter balance, ownership, expiry and topic-change cases](../tests/test_caller.py).

[12d SIMULATED caller and bank records](reports/12d-caller.md) covers T4–T5, M1–M6, G1–G4 and TC1/TC5. See [all 100 callers, credential upgrade, guest handling, ownership, commit failure and independent persistence checks](../tests/test_caller.py), [reconnect isolation](../tests/test_demo.py), [Chrome refresh and stale state](../scripts/live_check.js), [HTTPS rehearsal](../scripts/demo_check.sh) and the [360 and 1280 screenshots](reports/12d-sheet.jpg).

[12c ledger reliability](reports/12c-ledger.md) covers T1, E2 and D3 with [spend recovery and cap checks](../tests/test_ledger_recovery.py), [writer and audio cleanup](../tests/test_stream_lifetimes.py) and [SIMULATED barge-in during ledger writes](../tests/test_ledger_stress.py).

[12b voices](reports/12b-voices.md) covers T1, T5, M4–M5, G6 and D4–D5 with [waiting clips and cancellation](../tests/test_waiting.py), [Chrome playback](../tests/voice.test.js), [offline privacy checks](../tests/test_private_voice.py), [third-party disclosures](THIRD-PARTY.md) and [measured costs and timings](../bench/results-12b/).

[12a mixed-script replies](reports/12a-hinglish.md) covers T2 and M1 with zero English and Hindi routing changes against `061c0f1`, [Gnani transcript tests](../tests/test_evidence.py) and a [SIMULATED lost-card transfer](../tests/test_journeys.py).

[08d softphone disclosure](reports/08d-disclosure.md) covers G6 with [desktop and mobile screenshots](reports/08d-sheet.jpg).

[08c final documentation](reports/08c-final-docs.md) covers G6 and D4–D5, D7–D8 for `1eb8f66`. See the [typed results](EVALUATION.md) and [deck contact sheet](reports/08c-deck-sheet.jpg).

[10b](reports/10b-accessibility.md) covers accessibility bonus B3, T1–T3 and M7 with [call preferences](../tests/test_accessibility.py), [speech](../tests/test_gnani.py), [writer checks](../tests/test_live_correctness.py) and [default parity](../tests/test_legacy_languages.py).

[10a](reports/10a-languages.md) covers T1–T6, M1–M6, G1–G5 and E1–E2 with [regional selection](../tests/test_languages.py), [quantities](../tests/test_indic_numbers.py), [SIMULATED controls](../tests/test_regional_control.py) and [legacy prompt and reply checks](../tests/test_legacy_languages.py). Fix 1 adds the Marathi first-turn guard and [SIMULATED call screens](reports/10a-sheet.jpg) for T2 and M1.

[11c Fix 1](reports/07z-organiser-cases.md#11c-fix-1) covers T3, TC8 and E2 with [general-path questions](../tests/fixtures/general_11c.jsonl), [coverage and availability checks](../tests/test_table_speech.py) and [paired replay results](../bench/results-11c/fix1.json).

[11c](reports/07z-organiser-cases.md#11c) covers T3, TC8 and E2 with [cited recommendations](../dialogue/recommendations.py), [table speech](../dialogue/table_speech.py), [offline selection](../bench/results-11c/holdout.jsonl) and [SIMULATED turn results](../bench/results-11c/results.jsonl).

[11b](reports/11a-journeys.md#11b) covers T2, T6, M3, M5, M6 and TC2–TC5 with [multilingual closure and SIMULATED card transfer tests](../tests/test_journeys.py).

[11a fix 2](reports/11a-journeys.md#fix-2) covers T2–T6, M2–M6, TC1–TC8, G1–G5, E2 and D5. See [verification corrections, scope, masking, public ordering and writer outage tests](../tests/test_journeys.py), [free SIMULATED replay](../scripts/benchmark/organiser_replay.py), [new ledger and replay tests](../tests/test_organiser_cases.py), [routing comparison](../bench/results-11a/fix2/routes.json), [safety and spend audit](../bench/results-11a/fix2/audit.json) and [scores and regression replies](reports/07z-organiser-cases.md#fix-2).

[11a fix 1](reports/11a-journeys.md#fix-1) covers T2–T6, M2–M6, TC1–TC8, G1–G5, E2 and D5. See the [SIMULATED routing comparison](../bench/results-11a/fix1/routes.json), [correction and mixed agenda tests](../tests/test_journeys.py), [attempt audit and cumulative reservations](../bench/results-11a/fix1/audit.json) and [three score tables with regressions and missing grades](reports/07z-organiser-cases.md#fix-1).

[11a personal journeys](reports/11a-journeys.md) covers TC1–TC7, T2, T4–T6, M2–M6, G1–G5, E2 and D5. See [local personal routing](../dialogue/personal.py), [statement filters](../dialogue/history.py), [SIMULATED projections](../bank/reads.py), [class and public freeze tests](../tests/test_journeys.py), [browser trace](../bench/results-11a/integration.json) and [paired scores, regressions and limits](reports/07z-organiser-cases.md#after-11a).

[07z organiser evaluation](reports/07z-organiser-cases.md) measures TC1–TC8 and appendices A–H, T2–T6, M2–M6, E1–E2 and D5 on the frozen text path. [SIMULATED turn results](../bench/results-07z/results.jsonl) include first attempts and timeout replacements. [Offline scoring checks](../tests/test_organiser_cases.py) replay the committed evidence.

[08a submission guide](reports/08a-docs.md) covers D3–D7 at `094243f`. Earlier step reports record their own provider settings, test populations and timings. Use the [architecture](ARCHITECTURE.md) and [evaluation](EVALUATION.md) for the submission.
[07x accuracy round 1 and FIX1](reports/07x-round1.md) covers T2, T3, T6, M2, M3, M6, G3 and G5 with [public amount, per-part evidence, mixed-request receipt and condition tests](../tests/test_round1.py).


01 bootstrap · 02 voice · 03 bank and controls · 04 dialogue and KB · 05 escalation and audit ·
05a local integration · 06 deployment · 07 evaluation · 08 package. Banking, verification and queues are SIMULATED. Paid model and speech calls are real.
Paths in planned rows and items marked “later” are proposed. Step 03 covers the internal SIMULATED service. See [policy results](reports/03-policy-cases.md).
“Mapped” means the fixture and fallback were checked against inputs. [05a](reports/05a-local-integration.md) covers integrated synthetic turns with a browser keypad.
[02b](reports/02b-live-speech.md) adds loopback PCM, speech evaluation and rechecked J6 wording. [OpenAI socket smoke](../bench/results/smoke-openai.json) passed. Transcribe retry failed before the final pause fix. Human evaluation remains pending.
[02d speech](reports/02d-gnani-speech.md) covers T1, M1, M5, E1, E2, G4 and D5 with [streaming providers](../voice/gnani.py), [routing](../voice/routing.py) and [offline tests](../tests/test_gnani.py). See [paired metrics](../bench/results-02d/summary.json), [SIMULATED interruptions](../bench/results-02d/interrupt.jsonl) and [usage](../bench/results-02d/usage.json). Hindi is synthetic and the organiser references are provisional. D-101 selects Gnani across languages. FIX1 adds [hosted routing and spend checks](../tests/test_demo.py), [timeout and product tests](../tests/test_interrupt_harness.py), [product interruptions](../bench/results-02d/fix1/product.jsonl) and [shared spend](../bench/results-02d/fix1/usage.json).
FIX2 covers E2 and D5 with [shared ledger tests](../tests/test_demo.py), [fallback receipts](../tests/test_gnani.py) and [SIMULATED product spending](../bench/results-02d/fix2/usage.json).
T1 and E2 include [blocked synthesis cancellation](../tests/test_interruption.py) and [spoken stops](reports/02d-gnani-speech.md#fix2-speech-onset).
FIX2 item 4 covers T1, M2, M7 and G5 with the [recognition check](../voice/recognition.py), [multilingual retries and audit](../tests/test_recognition_retry.py) and [SIMULATED live receipt](../bench/results-02d/fix2/recognition.json).
T1, M2 and E2 include [repeated cuts](reports/02d-gnani-speech.md#fix2-repeated-interruptions), [multilingual audio results](../bench/results-02d/fix2/double-local.jsonl) and [spend reconciliation](../tests/test_speech_02d.py).

[04a frozen baseline](reports/04a-eval-freeze.md) covers T2–T4, M2, M5, J1–J6, E1–E2, G3–G5 and D5. See the [manifest](../bench/eval-v2/manifest.json), [offline evaluator](../scripts/eval_v2/) and [measured rows](../bench/results-v2/). Partial coverage only. New speech and human evaluation remain pending.

[04b dialogue and change-of-mind evidence](reports/04b-dialogue-llm.md) covers
T1–T5, M1–M6, J1–J6, TC5, TC6.04, E1–E2, G2–G5 and D5. See
[closed proposals](../dialogue/llm.py), [scope checks](../dialogue/actions.py),
[reviewed evidence](../dialogue/answers.py), [wording validator](../dialogue/wording.py),
[adapter replay](../tests/test_local.py), [live overlap regression](../tests/test_streaming.py),
[provider tests](../tests/test_llm.py) and [browser states](reports/04b-sheet.jpg).
The v2 scorer remains frozen. [Attempt two](../bench/results-04b/socket-2.json)
verified one ECOM write after keypad cancellation. Live latency missed target.
The [blind comparison](reports/04b-dialogue-llm.md#measured-comparison) shows lower
OpenAI citation coverage. Bedrock inference and human evaluation remain unverified.

[04c latency and routing](reports/04c-latency-cascade.md) covers T1–T5,
M2–M6, J1–J6, TC1–TC8, E1–E2, G2–G5 and D5. See the
[guarded socket](../app/live.py), [ordered playback](../voice/playback.py),
[closed proposals](../dialogue/llm.py), [public routing](../dialogue/rewrite.py),
[offline regressions](../tests/test_latency.py), [frozen comparison](../bench/results-04c/)
and [SIMULATED one-write check](../bench/results-04c/socket-2.json).
Loopback PCM and browser scheduling are proxies. Human playback, unsupported
product abstention and successful Bedrock access remain open.

[04d natural refusals](reports/04d-natural-refusals.md) covers T1–T3, T5–T6, M2–M5,
M7, J5, TC2, TC8, E2, G2, G4–G5 and D5. See [coverage](../dialogue/coverage.py),
[entitlement tests](../tests/test_refusals.py), [frozen manifest](../bench/eval-v3/SHA256SUMS)
and [measured outputs](../bench/results-04d/). Both synthetic sets passed with zero bank calls.
Aggregate p95, noisy speech coverage and independent human evaluation remain open.

[06a local production rehearsal](reports/06a-production-local.md) covers T1, T4–T6,
M3–M5, M7, G1–G4, D3 and D4. See the [06b runbook](DEPLOY.md),
[isolation, expiry and budget tests](../tests/test_demo.py), [TLS boundary checks](../scripts/demo_check.sh),
[real browser with fake providers](../scripts/demo_check.js) and [screens](reports/06a-sheet.jpg).
Native EC2, public ACME issuance, SSM delivery, disk encryption and paid speech remain outside this check.

[08f invitation expiry](reports/08f-expiry.md) covers D3 with the [runbook](DEPLOY.md) and [offline launcher tests](../tests/test_deploy.py).

[06b public SIMULATED rehearsal](reports/06b-aws-deploy.md) covers T1, T4–T6, M3–M7,
J1–J6, G1–G4, D1, D3–D5 and E2 in part. See the [stack](../infra/stack.yaml),
[operator checks](../tests/test_deploy.py), [WSS harness](../infra/rehearse.py),
[timeout fixture](../infra/timeout_replay.py), [attempts and receipts](../bench/results-06b/)
and [hosted screens](reports/06b-sheet.jpg). Public traffic used the retained EIP with
hostname verification. See the report for DNS, IAM and CI limitations.

[06c SIMULATED local redeploy rehearsal](reports/06c-redeploy.md) covers T1–T4, M3–M4,
G2, D3–D5 and E2 in part. See [operator commands](DEPLOY.md), [launcher tests](../tests/test_deploy.py),
[writer parity](../tests/test_compare_writers.py), [browser evidence](../bench/results-06c/local.json)
and [fake browser states](reports/06c-sheet.jpg). Two public replies missed the requested attribute.
Public first-audio timings and AWS validation remain open.

[07 evaluation for judges](EVALUATION.md) covers T1–T6, M2–M7, J1–J6, E1–E2, G1–G5 and D5–D6.
See [methods and limits](reports/07-benchmark.md), [measured results](../bench/results-07/summary.json),
[security receipts](../bench/results-07/security.json) and [live handoff](../bench/results-07/d6.json).
The three-second p95 target, independent human ratings and confidence calibration remain open.

[07b speech and product answers](reports/07b-speed-answers.md) covers T1–T3, M2, J1–J2, J4, TC1–TC2, TC8, E2, G3, G5 and D5.
See the [guarded stream](../app/live.py), [ordered synthesis](../voice/playback.py), [pause probes](../scripts/benchmark/pauses.py),
[public query forms](../kb/phrasing.py), [validated templates](../dialogue/answers.py), [scorer](../scripts/benchmark/products.py),
[regressions](../tests/test_products.py) and [measured rows](../bench/results-07b/). The [orchestrator’s prior result](../bench/results-07b/fix/independent-before.json) supersedes the original placeholder.
D-054 adds [public retrieval](../kb/retrieve.py), [grounded generation](../dialogue/generation.py), [clause checks](../dialogue/grounding.py),
[private routing and citation tests](../tests/test_grounded.py) and a [local product speech harness](../scripts/benchmark/product_voice.py).
See [updated evaluation](EVALUATION.md) and [fix receipts](../bench/results-07b/fix/). Independent after-fix scoring and human listening remain open.

[07s public schedules and follow-ups](reports/07s.md) covers T2, T3, M2, M3 and M6. See [multilingual product tests](../tests/test_public_subject.py), [paired validation](../bench/results-07s/replay.json) and [SIMULATED text receipts](../bench/results-07s/luna.json).

[07r public coverage](reports/07r.md) covers T2, T3, M2, M3 and M6. See [public-first tests](../tests/test_public_first.py).

[07q public answers and call continuity](reports/07q.md) covers T2, T3, T5, T6, M2 and M6. See [regressions](../tests/test_07q.py).

[07p public query corrections](reports/07p-small.md) covers T2, T3, M2 and TC2. See [multilingual regressions](../tests/test_small.py) and [FIX1 cases](../tests/test_small_fix.py).

[07m inheritance](reports/07m-inherit.md) covers T2, T3, M2 and TC2. See [call history](../dialogue/queries.py) and [generated scripts](../tests/test_inherit.py).

[07l material conditions](reports/07l-material-clarify.md) covers T2, T3, M2, TC2 and E2 in part. See [candidate selection](../dialogue/material.py), [clarifications](../dialogue/query_questions.py) and [omission oracle](../scripts/benchmark/material_edges.py).

[07k structured queries](reports/07k-structured-query.md) covers T2, T3, M2, TC2 and E2 in part. See the [public language](../dialogue/queries.py), [execution](../dialogue/query_executor.py) and [table oracle](../scripts/benchmark/query_edges.py).

[07j applicability](reports/07j-trust-row.md) covers T2–T4, M2–M4, G3, G5, TC1–TC3 and E2 in part. See [condition evidence](../dialogue/operations.py) and [number roles](../dialogue/number_roles.py).

[07i correctness](reports/07i-correctness.md) covers T2–T6, M2–M6, G2–G5 and E2 in part. See [operations](../dialogue/operations.py), [speech regressions](../tests/test_operations.py), [agenda and privacy](../tests/test_coverage_flow.py), [live fallback checks](../tests/test_live_correctness.py) and [validation replay](../bench/results-07i/replay.json).

[07h and FIX1](reports/07h-compare.md) cover T2–T6, M2–M7, TC1–TC7, G2–G5 and E2 in part. See [transfer checks](../control/capabilities.py), [multilingual regressions](../tests/test_transfer_guard.py), [validation replay](../bench/results-07h/transfer-fix1.json), [boundaries](../bench/results-07h/edges.json), [agenda](../bench/results-07h/agenda-fix1.json), [SIMULATED integration](../bench/results-07h/integration.json), [compact retrieval](../kb/compact.py), [writer comparison](../scripts/benchmark/compare_writers.py) and [wire tests](../tests/test_prompt_cache.py). Semantic grading and live 24h cache measurements remain separate.

[07g Fix 2](reports/07g-binding.md#fix-2--current-conditions-and-spoken-answers) covers T2, T3, M2, TC1, TC2, TC4, TC8 and E2 in part. See [current conditions](../dialogue/call_state.py), [spoken slots](../dialogue/row_speech.py), [multilingual changes of mind](../tests/test_binding_switches.py) and [paired replay](../bench/results-07g/fix2.json). Fresh semantic and listener evaluations remain open.

[07g cache follow-up](reports/07g-binding.md#cache-follow-up--offline-only) covers T2, T3, G2 and E2 in part. [Wire tests](../tests/test_prompt_cache.py) verify the shared publication, cache key and numeric-only hosted logs. [Offline measurements](../bench/results-07g/cache.json) include cost scenarios. Provider cache reuse remains unmeasured after the change.

[07g bound evidence and outcomes](reports/07g-binding.md) covers T2–T6, M2–M6, TC1–TC5, TC8, G2–G5 and E2 in part. See the [call state](../dialogue/call_state.py), [row and prose rendering](../dialogue/bound.py), [SIMULATED regressions](../tests/test_binding.py), [offline receipts](../bench/results-07g/offline.json) and [rubrics](../scripts/benchmark/rubrics.py). Sealed accuracy and speech remain separate evaluations.

The [07f follow-up audit](reports/07f-flow-precision.md#follow-up-audit) covers T2–T6, M2–M6, TC1–TC5, G2, G3, G5 and E2 in part. See [public boundaries](../dialogue/routing.py), [multilingual checks](../tests/test_flow_precision.py), [provider failure tests](../tests/test_writer_recovery.py) and [receipt metrics](../scripts/benchmark/probe_validation.py).

[07f mixed call flow and precision](reports/07f-flow-precision.md) covers T2–T6, M2–M6, TC1–TC5, G2–G5 and E2 in part. See [closed intents](../dialogue/planner.py), [call flow](../control/conversation.py), [numeric checks](../dialogue/quantities.py) and [SIMULATED replays](../tests/test_flow_precision.py).

[07e whole-KB answer path](reports/07e-probe-path.md) covers T2–T6, M2–M6, TC1–TC5, TC8, G2–G5 and E2 in part. See the [D-075 writer and checks](../dialogue/probe.py), [protected work queue](../control/conversation.py), [offer acceptance](../control/local.py), [offline scripts](../tests/test_answer_flow.py), [variant regressions](../tests/test_rate_table.py) and [SIMULATED replay](../scripts/benchmark/probe_validation.py). Independent accuracy grading belongs to the orchestrator.

[07c public product answers](reports/07c-answers.md) covers T1–T3, T5, M2–M5, J1, TC1–TC5, TC8, G2–G5, E2 and D5.
D-074 covers T2–T3, M2, TC1–TC2, TC8 and E2 with the [SIMULATED publication](../bench/results-07d/coverage.md), [selection and readback](../dialogue/tariffs.py), [source and boundary tests](../tests/test_rate_table.py) and [report](reports/07d-rate-table.md).
D-073 covers T2–T3, T6, M2, G5 and TC2 with [public flow checks](../dialogue/completeness.py) and [multi-turn regressions](../tests/test_answer_flow.py).
D-071 covers T1–T3, T6, M2–M4, TC1–TC2, TC8 and E2 with [provider failover](../dialogue/cache_writer.py), [claim checks](../dialogue/cache_checks.py), [streaming and mixed-turn tests](../tests/test_cache_stream.py), [SIMULATED validation smoke](../bench/results-07c/d071/smoke.json) and [deployment guidance](DEPLOY.md). Independent scoring remains external.
D-066 covers T3, TC1–TC2 and E2 with [cache checks](../dialogue/cache_checks.py), [one-call and claim regressions](../tests/test_two_tier.py) and [text smoke timings](../bench/results-07c/d066/smoke.json).
D-065 adds the [two-tier router](../dialogue/generation.py), [condition binding](../dialogue/binding.py), [mutation tests](../tests/test_two_tier.py), [version audit](../control/local.py) and [validation evidence](../bench/results-07c/d065/).
The catalogue update adds [section selection and claim checks](../tests/test_evidence.py), [field gating](../dialogue/holdings.py), [team selection](../dialogue/teams.py) and [verification retry coverage](../tests/test_conversation.py) for T2–T6 and M2–M6.
D-063 links the [index build](../kb/chunks.py), [PostgreSQL retrieval](../kb/postgres.py),
[planner](../dialogue/generation.py), [quote and FD column checks](../dialogue/evidence.py),
[call ordering](../tests/test_conversation.py), [version and index tests](../tests/test_pg_kb.py),
[architecture](ARCHITECTURE.md),
[public routing](../tests/test_boundaries.py), [menu](../bench/eval-07c/public-manifest.json),
[interruption](../tests/test_interruption.py), [verified synthesis](../tests/test_opening.py) and
[measured rows](../bench/results-07c/). Independent grading and human listening remain open.

| ID | Step | Code or artefact | Tests or review | Status |
|---|---|---|---|---|
| T1 | 02,02b,04b,07 | voice/, web/softphone.html, app/live.py | tests/voice.test.js, [synthetic replay](reports/02-replay.json) | Live PCM and cancellation via scripts/live_check.py. [OpenAI and Transcribe checks](../tests/test_streaming.py), [contact sheet](reports/02b-sheet.jpg) |
| T2 | 04,04a,04b,05 | dialogue/session.py | tests/test_dialogue.py | Typed provider proposals, fixed fallback, clarification and preferred language. Statistical calibration pending |
| T3 | 01,04,04a,04b | kb/search.py, dialogue/answers.py | tests/test_kb.py, [retrieval audit](reports/04-dialogue-kb.md) | Reviewed templates and dated slabs. No earnings basis |
| T4 | 01,03,04a | bank/reads.py, bank/writes.py, db/schema.sql | tests/test_reads.py, tests/test_control.py | Verified, SIMULATED |
| T5 | 01,03,06a,06b,07 | control/, app/contracts.py, app/main.py | tests/test_internal.py, tests/test_control.py, tests/test_demo.py, scripts/demo_check.sh | Policy, private routes and local TLS verified. Hosted TLS, encrypted disk, WSS and private console verified in 06b |
| T6 | 03,05,07 | control/queue.py, db/schema.sql, app/console.py | tests/test_queue.py, tests/test_console.py, [captures](reports/05-sheet.jpg) | SIMULATED queue and journey counts verified, audio latency unavailable |
| M1 | 02,04 | voice/session.js, voice/speak.py, web/phone.js | [greetings, switches and status panel](reports/02-voice-spike.md#screenshots) | 04b detector and reply preference separated, local and OpenAI TTS |
| M2 | 04,04a | dialogue/session.py | tests/test_dialogue.py MT A–H | [Session replay](../scripts/speech_entities.py), partial intent and entity coverage |
| M3 | 03,05a | control/verifier.py, bank/seed.py, control/local.py | tests/test_control.py, tests/test_seed.py, [browser replay](../scripts/integration.js) | Track paused, retry and customer lockout verified |
| M4 | 01,03 | bank/reads.py, control/policy.py | tests/test_reads.py, tests/test_policy_cases.py | Verified, scoped data |
| M5 | 03,04a,05a | control/policy.py, bank/writes.py, control/local.py | tests/test_control.py, tests/test_internal.py, [browser replay](../scripts/integration.js) | Separate keypad, invalidation, replay and concurrent delivery verified |
| M6 | 04,05,05a | dialogue/session.py, control/queue.py, control/local.py | tests/test_queue.py, [browser replay](../scripts/integration.js) | Outcome, pending receipt and acknowledged retry verified |
| M7 | 03,05,05a | audit_event, app/console.py, control/local.py | tests/test_seed.py, tests/test_console.py, [browser replay](../scripts/integration.js) | UTC timeline matched console by call and transfer reference |
| J1 | 01,04,04a,05a,06b,07 | dialogue/answers.py, control/local.py | tests/test_dialogue.py, [browser replay](../scripts/integration.js) | Cited comparison and dated rates in phone, no estimate |
| J2 | 01,03,04,04a,05a,06b,07 | bank/reads.py, control/policy.py, dialogue/, control/local.py | tests/test_dialogue.py, tests/test_reads.py, [browser replay](../scripts/integration.js) | Hindi verification retry, ordered selection and English balance checked against seed |
| J3 | 01,03,04,04a,05a,06b,07 | control/policy.py, bank/writes.py, dialogue/, control/local.py | tests/test_dialogue.py, tests/test_control.py, [browser replay](../scripts/integration.js) | One TEMPORARY write after independent confirmation, duplicate rejected |
| J4 | 04a,05,05a,06b,07 | control/queue.py, scripts/queue_demo.py, control/local.py | tests/test_queue.py, [console](reports/05-sheet.jpg), [browser replay](../scripts/integration.js) | Hinglish Card Disputes receipt matched in console |
| J5 | 03,04a,05,05a,06b,07 | control/policy.py, audit_event, control/local.py | tests/test_control.py, [browser replay](../scripts/integration.js) | Forced denials, zero bank calls and independent UNBLOCKED check |
| J6 | 03,04a,05,05a,06b,07 | bank/writes.py, control/, dialogue/, control/local.py | tests/test_console.py, tests/test_control.py, [browser replay](../scripts/integration.js) | 02b tests/test_local.py verifies rechecked block wording and Cards. Lost response stays PENDING internally |
| E1 | 01,04a,07 | data/organiser/Recordings, tests/fixtures/test_cases.jsonl | tests/test_cases.py, tests/test_speech.py | 02b [strict, romanised and Session scores](../bench/results/comparison.md), organiser references unverified |
| E2 | 02,04a,06b,07 | scripts/replay.js | [timing records](reports/02-replay.json). [06b internet PCM and ledger](reports/06b-aws-deploy.md#latency-and-cost) | 02b partial/final, Kajal first read and browser stop. End-to-end human measures pending |
| G1 | 01,03,06a,07 | data/organiser/README.md, app/, bank/ | tests/test_internal.py, tests/test_policy_cases.py | Verified for 01, 03 and local 06a. Hosted restart verified in 06b |
| G2 | 03,04,07 | control/verifier.py, app/contracts.py, dialogue/ | tests/test_dialogue.py, tests/test_internal.py, tests/test_seed.py | Partial, offline text and API and audit sinks |
| G3 | 03,04,04a,07 | control/policy.py, bank/writes.py, dialogue/ | tests/test_dialogue.py, tests/test_control.py | Partial, offline text and outcomes before speech |
| G4 | 03,04a,07 | control/, app/main.py | tests/test_control.py, tests/test_internal.py | Verified, service boundary |
| G5 | 04,04a,05,07 | dialogue/session.py, control/queue.py | tests/test_dialogue.py, tests/test_queue.py | Named offline offers and accepted transfers |
| G6 | 08c | [Disclosures](../README.md#disclosures) | Provider and data review | Limitations documented |
| D1 | 02–05,05a,06b | integrated prototype, control/local.py | J1–J6, [browser replay](../scripts/integration.js). [06b hosted journeys](reports/06b-aws-deploy.md#internet-rehearsal) | [Synthetic J1–J6](reports/05a-local-integration.md) verified, separate 02b speech smoke |
| D2 | 08e | [Script](video/SCRIPT.md), [guide](video/RECORDING-GUIDE.md), [typed rehearsal and synthetic edit](reports/08e-rehearsal.md) | Four typed calls and synthetic pipeline passed | Partial. Live recording, adverse traces and playback pending |
| D3 | 08a | [Quick start](../README.md#quick-start), [runbook](DEPLOY.md) | Local rehearsal and CI instructions | Documented |
| D4 | 08c | [Architecture](ARCHITECTURE.md) | Call flow and retrieval | Both diagrams rendered |
| D5 | 08c | [Evaluation](EVALUATION.md) | Speech, cost and text methodology | Final typed results and limitations documented |
| D6 | 08a | [Audit trail](reports/d6-audit-trail.md) | Local typed call, fake speech and Luna | SIMULATED receipt recorded |
| D7 | 08c | [Disclosures](../README.md#disclosures) | G6 review | Documented |
| D8 | 08c | [PowerPoint](../deck/AU-Voice-Assist.pptx) and [rebuild instructions](reports/08c-final-docs.md) | 14 slides, speaker notes and SIMULATED captures | Deck ready. Owner submission and receipt pending. |
| TC1 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md, dialogue/ | tests/test_dialogue.py, tests/test_cases.py, tests/test_policy_cases.py | Partial, offline text and auth-required annotations |
| TC2 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md, dialogue/ | tests/test_dialogue.py, tests/test_cases.py, tests/test_policy_cases.py | Partial, offline text and auth-required annotations |
| TC3 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC4 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC5 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC6 | 01,03,04,04b,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC7 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC8 | 01,04,05,07 | dialogue/answers.py, kb/search.py | tests/test_dialogue.py, scripts/evaluate_kb.py | Both languages, conditional guidance and abstentions |
