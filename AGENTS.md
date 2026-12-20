# BharatVoice (AU Voice Assist): rules for implementors

Our entry for AU Small Finance Bank's AUreka hackathon, use case 3: a multilingual (English, Hindi, Hinglish)
inbound voice agent for banking, demonstrated to judges. Owner: Yash Kumar Vaibhav (team GitBooster, solo).
This repository is public. Keep operator credentials and private evaluation inputs outside it.

Read first: `docs/SPEC.md` (requirement IDs), `docs/TRACEABILITY.md`, and the prompt for your step.

## Hard rules

1. **Data:** only the organisers' synthetic data in `data/organiser/` or data you generate as synthetic. Every
   simulated integration is labelled SIMULATED (API responses, UI, docs).
2. **Secrets of customers:** never ask for, store, log, speak or send to a model a PIN, password, CVV or OTP. The demo
   verification code is entered on the softphone keypad and checked only by the verifier; it never appears in
   transcripts, logs, model prompts or speech.
3. **The model proposes, code decides.** No path from the dialogue/LLM layer to the mock bank API except through the
   policy/control service. Authentication, authorisation and confirmation are enforced in code. Never tell the caller
   an action succeeded without a verified system result.
4. **Grounding:** product answers come only from the KB passages, with a citation (file, section/page, effective
   date). Never invent rates, charges or eligibility.
5. **Masking:** only last-four labels leave the bank layer (speech, UI, logs, model prompts).
6. **App secrets** (API keys) never in git: `.env` is gitignored, `.env.example` lists names only; the app reads
   the environment or AWS SSM at start-up.
7. **AWS:** create no AWS resource unless your prompt says so. Region `ap-south-1`; tags `Owner=yashkumarvaibhav`,
   `Project=GitBooster` (organiser manual). Use only `AWS_PROFILE=aureka` (SSO, short-lived); never access keys. No real
   personal data and no stored audio in the AWS account; on-demand calls only, with `max_tokens` and turn caps on Bedrock.
8. **Tests:** fast unit tests locally are fine as a pre-check; GitHub Actions on your pushed tip is the gate. Keep CI
   quick (dependency cache, no matrix): the repo runs on limited free minutes.
9. **Git:** work only on your `task/NN-name` branch; small commits pushed often; never push to `main`. No
   `Co-authored-by:` trailer and no "generated with" line in commits or PR text.
10. **UI:** no UI code unless your prompt links mockups the owner approved.
   **Screenshots never go in git**: write them to `docs/reports/NN-screens/` (gitignored); CI uploads them as the
   artifact `screens-<sha>`. Commit one contact sheet per step, `docs/reports/NN-sheet.jpg` (≤ 1 MB, made with
   `../tools/contact-sheet.py` or equivalent), and link that. The submitted source zip must stay under 50 MB.
11. **Honest numbers:** latency, WER and accuracy figures come only from measured runs whose outputs are committed.
12. **Report:** keep `docs/reports/NN-name.md` with a Progress section at the top, update `docs/TRACEABILITY.md`,
    and finish with one line `NN DONE <tip sha> CI <run ids>`.

## Defaults (change only with a reason in your report)

Python 3.12 managed with uv, FastAPI, Pydantic v2, PostgreSQL 16, pytest, ruff; Docker Compose for local runs; plain
HTML/JS for browser pages. Suggested layout: `app/` (API), `bank/` (mock bank API + seed), `control/` (policy,
verifier), `dialogue/`, `kb/`, `voice/`, `web/`, `db/`, `data/organiser/`, `data/kb/`, `tests/`, `scripts/`, `docs/`.
