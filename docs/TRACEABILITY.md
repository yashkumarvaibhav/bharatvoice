# Requirement coverage

01 bootstrap · 02 voice · 03 bank and controls · 04 dialogue and KB · 05 escalation and audit ·
06 deployment · 07 evaluation · 08 package. All integrations are SIMULATED.
Paths in planned rows and items marked “later” are proposed. Step 03 covers the internal SIMULATED service. See [policy results](reports/03-policy-cases.md).
“Mapped” means the fixture and fallback were checked against inputs. Integrated voice replay is still pending.

| ID | Step | Code or artefact | Tests or review | Status |
|---|---|---|---|---|
| T1 | 02,07 | voice/, web/softphone.html | tests/voice.test.js, [synthetic replay](reports/02-replay.json) | Partial, offline greetings and interruption. Live STT blocked |
| T2 | 04,05 | dialogue/ | context, correction and outage replay | Planned |
| T3 | 01,04 | kb/extract.py, kb/search.py, data/kb/passages.jsonl | tests/test_kb.py, later citation and conflict checks | Partial, retrieval |
| T4 | 01,03 | bank/reads.py, bank/writes.py, db/schema.sql | tests/test_reads.py, tests/test_control.py | Verified, SIMULATED |
| T5 | 01,03,06,07 | control/, app/contracts.py, app/main.py | tests/test_internal.py, tests/test_control.py, later deployment checks | Partial, policy and import boundary |
| T6 | 03,05,07 | db/schema.sql, control/policy.py | tests/test_control.py, later queues and analytics | Partial, events |
| M1 | 02,04 | voice/session.js, voice/speak.py, web/phone.js | [greetings, switches and status panel](reports/02-voice-spike.md#screenshots) | In-memory button choice, offline TTS and text fallback. Spoken selection blocked |
| M2 | 04 | dialogue/ | MT A–F replay | Planned |
| M3 | 03 | control/verifier.py, bank/seed.py | tests/test_control.py, tests/test_seed.py | Verified, keypad API |
| M4 | 01,03 | bank/reads.py, control/policy.py | tests/test_reads.py, tests/test_policy_cases.py | Verified, scoped data |
| M5 | 03 | control/policy.py, bank/writes.py | tests/test_control.py, tests/test_internal.py | Verified, keypad binding |
| M6 | 04,05 | dialogue/ and queues | pending and acknowledged outcomes | Planned |
| M7 | 03,05 | audit_event, control/policy.py | tests/test_seed.py, tests/test_control.py | Partial, reporting later |
| J1 | 01,04,07 | kb/search.py, later dialogue/ | tests/test_kb.py, later FD follow-up | Partial, evidence rows |
| J2 | 01,03,04,07 | bank/reads.py, control/policy.py | tests/test_reads.py | Partial, ordered selection |
| J3 | 01,03,04,07 | control/policy.py, bank/writes.py | tests/test_control.py | Partial, concurrent replay |
| J4 | 05,07 | queues | Card Disputes receipt | Planned |
| J5 | 03,05,07 | control/policy.py, audit_event | tests/test_control.py | Verified, forced denial |
| J6 | 03,05,07 | bank/writes.py, control/policy.py | tests/test_control.py | Partial, reconciliation without success, handoff later |
| E1 | 01,07 | data/organiser/Recordings, tests/fixtures/test_cases.jsonl | tests/test_cases.py, later scored replay | Partial, inputs only |
| E2 | 02,07 | scripts/replay.js | [timing records](reports/02-replay.json) | Partial, browser first audio and barge-in only |
| G1 | 01,03,07 | data/organiser/README.md, app/, bank/ | tests/test_internal.py, tests/test_policy_cases.py | Verified for 01 and 03 |
| G2 | 03,04,07 | control/verifier.py, app/contracts.py | tests/test_internal.py, tests/test_seed.py | Partial, API and audit sinks |
| G3 | 03,04,07 | control/policy.py, bank/writes.py | tests/test_control.py | Partial, outcomes before speech |
| G4 | 03,07 | control/, app/main.py | tests/test_control.py, tests/test_internal.py | Verified, service boundary |
| G5 | 04,05,07 | dialogue/ and queues | low confidence and MTG | Planned |
| G6 | 01,08 | data/organiser/README.md, later release inventory | provenance and manifest review | Partial, data |
| D1 | 02–06 | integrated prototype | J1–J6 | Planned |
| D2 | 08 | live and recorded demo | rehearsal and playback | Planned |
| D3 | 01,03,08 | README.md, Dockerfile, compose.yaml, Makefile, uv.lock, .github/workflows/ci.yml | tests/test_health.py, Compose smoke and CI | Verified for 01 and 03 |
| D4 | 08 | architecture overview | trust boundary walkthrough | Planned |
| D5 | 07,08 | evaluation report | reproduce E1–E2 | Planned |
| D6 | 05,08 | redacted audit sample | reconstruct M7 | Planned |
| D7 | 08 | disclosures | G6 review | Planned |
| D8 | 08 | HackerEarth form | owner receipt | Planned |
| TC1 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC2 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC3 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC4 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC5 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC6 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC7 | 01,03,04,05,07 | docs/TEST-CASES.md, docs/reports/03-policy-cases.md | tests/test_cases.py, tests/test_policy_cases.py | Partial, auth-required annotations |
| TC8 | 01,03,04,05,07 | tests/fixtures/test_cases.jsonl, docs/TEST-CASES.md | tests/test_cases.py and later TC8 replay | Mapped |
