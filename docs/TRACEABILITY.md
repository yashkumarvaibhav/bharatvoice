# Requirement coverage

01 bootstrap · 02 voice · 03 bank and controls · 04 dialogue and KB · 05 escalation and audit ·
06 deployment · 07 evaluation · 08 package. All integrations are SIMULATED.
Paths in planned rows and items marked “later” are proposed. Evidence in tests/ is local to step 01.
“Mapped” means the fixture and fallback were checked against inputs. Journey execution is still pending.

| ID | Step | Code or artefact | Tests or review | Status |
|---|---|---|---|---|
| T1 | 02,07 | voice/ | language and interruption replay | Planned |
| T2 | 04,05 | dialogue/ | context, correction and outage replay | Planned |
| T3 | 01,04 | kb/extract.py, kb/search.py, data/kb/passages.jsonl | tests/test_kb.py, later citation and conflict checks | Partial, retrieval |
| T4 | 01,03 | db/schema.sql, bank/seed.py | tests/test_seed.py, later read and write contract | Partial, data |
| T5 | 01,03,06,07 | db/schema.sql, later control/ and deployment | tests/test_seed.py, later adversarial and encryption checks | Partial, labels |
| T6 | 05,07 | audit and queues | acknowledgement and event reconstruction | Planned |
| M1 | 02,04 | voice/ and dialogue/ | greeting replay | Planned |
| M2 | 04 | dialogue/ | MT A–F replay | Planned |
| M3 | 03 | control/verifier | session binding and expiry | Planned |
| M4 | 01,03 | bank/seed.py, later bank API | tests/test_seed.py, later scoped reads | Partial, data |
| M5 | 03 | control/ | stale, replayed and mismatched events | Planned |
| M6 | 04,05 | dialogue/ and queues | pending and acknowledged outcomes | Planned |
| M7 | 05 | audit store | event completeness | Planned |
| J1 | 01,04,07 | kb/search.py, later dialogue/ | tests/test_kb.py, later FD follow-up | Partial, evidence rows |
| J2 | 01,03,04,07 | db/schema.sql, later control/ | tests/test_seed.py, later bilingual replay | Partial, labels |
| J3 | 01,03,04,07 | db/schema.sql, later control/ | tests/test_seed.py, later one confirmed write | Partial, state |
| J4 | 05,07 | queues | Card Disputes receipt | Planned |
| J5 | 03,05,07 | control/ and audit | forced proposal denial | Planned |
| J6 | 03,05,07 | bank API and audit | timeout before and after commit | Planned |
| E1 | 01,07 | data/organiser/Recordings, tests/fixtures/test_cases.jsonl | tests/test_cases.py, later scored replay | Partial, inputs only |
| E2 | 07 | benchmark report | latency, security, completion and cost rerun | Planned |
| G1 | 01,03,07 | data/organiser/README.md, app/main.py, bank/seed.py | source comparison, tests/test_health.py, tests/test_seed.py | Verified for 01 |
| G2 | 03,04,07 | verifier and filters | sink inspection | Planned |
| G3 | 03,04,07 | result templates | J6 replay | Planned |
| G4 | 03,07 | control/ | J5 and duplicate writes | Planned |
| G5 | 04,05,07 | dialogue/ and queues | low confidence and MTG | Planned |
| G6 | 01,08 | data/organiser/README.md, later release inventory | provenance and manifest review | Partial, data |
| D1 | 02–06 | integrated prototype | J1–J6 | Planned |
| D2 | 08 | live and recorded demo | rehearsal and playback | Planned |
| D3 | 01,08 | README.md, Dockerfile, compose.yaml, Makefile, uv.lock, .github/workflows/ci.yml | tests/test_health.py, Compose smoke and CI | Verified for 01 |
| D4 | 08 | architecture overview | trust boundary walkthrough | Planned |
| D5 | 07,08 | evaluation report | reproduce E1–E2 | Planned |
| D6 | 05,08 | redacted audit sample | reconstruct M7 | Planned |
| D7 | 08 | disclosures | G6 review | Planned |
| D8 | 08 | HackerEarth form | owner receipt | Planned |
| TC1 | 01,03,04,05,07 | tests/fixtures/test_cases.jsonl, docs/TEST-CASES.md | tests/test_cases.py and later TC1 replay | Mapped |
| TC2 | 01,03,04,05,07 | tests/fixtures/test_cases.jsonl, docs/TEST-CASES.md | tests/test_cases.py and later TC2 replay | Mapped |
| TC3 | 01,03,04,05,07 | tests/fixtures/test_cases.jsonl, docs/TEST-CASES.md | tests/test_cases.py and later TC3 replay | Mapped |
| TC4 | 01,03,04,05,07 | tests/fixtures/test_cases.jsonl, docs/TEST-CASES.md | tests/test_cases.py and later TC4 replay | Mapped |
| TC5 | 01,03,04,05,07 | tests/fixtures/test_cases.jsonl, docs/TEST-CASES.md | tests/test_cases.py and later TC5 replay | Mapped |
| TC6 | 01,03,04,05,07 | tests/fixtures/test_cases.jsonl, docs/TEST-CASES.md | tests/test_cases.py and later TC6 replay | Mapped |
| TC7 | 01,03,04,05,07 | tests/fixtures/test_cases.jsonl, docs/TEST-CASES.md | tests/test_cases.py and later TC7 replay | Mapped |
| TC8 | 01,03,04,05,07 | tests/fixtures/test_cases.jsonl, docs/TEST-CASES.md | tests/test_cases.py and later TC8 replay | Mapped |
