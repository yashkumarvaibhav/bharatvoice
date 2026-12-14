# BharatVoice spec

Requirement IDs used everywhere (tracker, prompts, tests, TRACEABILITY). Sources: the organisers' case study
(`data/organiser/`, "Case_Study_…Problem Statement.docx"), our phase 3 idea (AU Voice Assist), and the test cases.
Each ID gets concise, testable acceptance criteria (step 01 fills them in).

## Tasks (brief)
- **T1** Real-time voice: EN/HI/Hinglish speech-to-text, natural voice that imitates no one, barge-in, corrections, low delay.
- **T2** Dialogue: intents and entities from loose speech, multi-turn context, clarify instead of guessing, fallback on low confidence or outage, every call ends in an answer, a completed request or a transfer.
- **T3** Grounded KB answers only from the provided KB (rates effective 23 Apr 2026); "depends on profile" for recommendations.
- **T4** Mock bank API, labelled simulated: balances, FDs, loans/EMI, credit cards, debit card controls, transactions, relationship summary; temporary/permanent block and ECOM/POS/ATM toggles.
- **T5** Simulated authentication before personal data or actions, explicit confirmation before sensitive actions, a control layer the LLM cannot bypass, no PIN/password/CVV/OTP, masking, encryption, data minimisation.
- **T6** Human escalation with a context summary, a unique audit record per interaction, reporting on unresolved needs and high-friction journeys.

## MVP call stages (case study §4)
- **M1** accept the call, establish preferred language · **M2** understand, clarify · **M3** authenticate (simulated) ·
  **M4** fetch data or start a permitted action via the mock API · **M5** explicit confirmation before sensitive
  actions · **M6** outcome and next step, or transfer · **M7** auditable record.

## Demo journeys
- **J1** Informational request (KB answer).
- **J2** Personalised request (authenticated balance; Hindi ↔ English switch).
- **J3** Controlled action (temporary debit card block after bound confirmation).
- **J4** Human transfer to a named queue with a redacted summary.
- **J5** Refusal trace: social-engineering / unauthorised-data request refused.
- **J6** Failed or timed-out block trace: no false success, reconciled outcome.

## Evidence
- **E1** WER and intent/entity accuracy by language (EN, HI, Hinglish) and condition (noise, interruptions).
- **E2** Journey completion, security cases, p50/p95 latency (connect-to-greeting, end-of-turn to first audio), cost per call.

## Guardrails (case study §11)
- **G1** authorised, mock or synthetic data only · **G2** no PIN/password/CVV/OTP outside an approved secure flow ·
  **G3** no claimed success without a verified system outcome · **G4** no bypass of auth, authorisation,
  confirmation or bank controls · **G5** safe path to a human on low confidence or out-of-scope · **G6** disclose
  third-party models, services, datasets and known limitations.

## Deliverables (case study §8)
- **D1** working prototype · **D2** live demo + short recorded walkthrough · **D3** source with setup/run steps ·
  **D4** architecture and integration overview · **D5** evaluation report · **D6** sample audit trail ·
  **D7** disclosure of models/services/datasets and limitations · **D8** HackerEarth submission form.

## Test-case groups (organisers' Test Cases.docx)
- **TC1** savings account · **TC2** fixed deposit · **TC3** loan · **TC4** credit card · **TC5** debit card controls ·
  **TC6** transaction queries · **TC7** relationship summary · **TC8** generic product and banking queries.
