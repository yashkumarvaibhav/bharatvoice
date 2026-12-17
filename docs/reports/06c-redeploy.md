# 06c · Retained host and SIMULATED local rehearsal

## Progress

- Based on fbeaff2. No AWS commands, deployment, main merge, UI or answer-logic changes.
- [Launcher and operator tests](../../tests/test_deploy.py) cover the committed boot script, closed defaults, invalid caps, app checks, file-only uploads and the explicit indexer's shared ledger. A local Git rehearsal checked the sparse paths on an empty checkout and a revision update. Live SSM delivery, ARM build and the retained database migration still require owner review.
- [Operator handoff](../DEPLOY.md) covers the first migration, subsequent windows and shutdown. The old host can start its old service before the first SSM update. Keep invitations private. Review the browser disclosure, which still names only OpenAI, before external use.

## Hosted configuration

The old template already read Meta. The retained launcher predates that change. The new launcher reads both Meta and Gnani alongside the OpenAI demo key after building. Compose already routes the keys to the app alone. The two new provider parameters have independent rotation and retirement. The service consumes approved integer daily and cumulative cents once from /run. Closed defaults still allow health checks.

The original sparse checkout missed the index script, rate table and public manifest. The launcher refreshes the pinned checkout and image, preserves the project and volumes, enables vector and checks the approved index before live ingress. Only an explicit approved index build may spend on corpus embeddings.

## Product path

No wiring change was needed. The Gnani launcher selects cascade. Both live.open_call and compare_writers.evaluation_writer in product mode use live.product_writer. Both calls use LocalCall with cascade enabled, compact evidence, structured queries, Luna low, the same deadline and Ember fallback when configured. Evaluation adds credential and recording hooks. The [regression](../../tests/test_compare_writers.py) compares actual session configurations without inference. This establishes configuration parity, not identical recognition or model outputs.

## Browser evidence

[Measurements and ledger](../../bench/results-06c/local.json) · [Free rehearsal sheet](06c-sheet.jpg)

The production Compose check with fake providers passed at all seven widths from 360 to 1920, with TLS, WSS, keypad verification, confirmation and limits. For live speech, a disposable Compose project used the same application and an in-process reduction of the Gnani ceiling to 10 credits, with both USD caps at five cents. The matching 2,408 public KB rows came from the existing local pgvector index. Chrome used the real softphone and a synthetic Web Audio microphone fed by Gnani stock speech. Meta stayed unset to avoid unapproved provider use. Two greeting-only starts preceded the questions due to reversed caller synthesis arguments.

| Input | Observed reply | Result |
|---|---|---|
| English minimum FD tenure | The minimum deposit for the FD is Rs 1,000. | Wrong attribute, casa-t28-1 |
| Hindi minimum FD tenure | FD के लिए न्यूनतम जमा राशि Rs 1,000 है। | Wrong attribute, casa-t28-1 |
| Hinglish maximum FD tenure | FD के लिए अवधि 7 दिन से 10 साल है। | Correct range from casa-p948, reply tagged Hindi |
| Primary savings balance | Secure keypad prompt, then Account ending 0001 has ₹946213. | Mic paused. Verification preceded the SIMULATED bank read |

The English and Hindi citation supports the amount only. The tenure passage is CASA+TD KB.docx, AU Term Deposits, Fixed Deposit, Key Features, with no stated effective date. There is no saved ASR transcript to isolate recognition from downstream selection.

The browser measured 14,428 ms from last speech to the verification prompt and 1,107 ms from WSS verification submission to first balance PCM. Public claims streamed before the final view. The browser timer requires a populated view, so those three values are missing. No second paid run was made.

OpenAI settled USD 0.00270005 with USD 0.00443550 retained without token usage, a total ledger charge of USD 0.00713555. Gnani metered 1.580422224 credits including synthetic caller audio and both preliminary greetings. These are application ledger figures, not invoices.
