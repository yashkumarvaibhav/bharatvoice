# 05a Local integration · SIMULATED

## Progress

- Started at fbca70c. Reviewed the approved softphone and console, SPEC, traceability, Control contract and reports 02–05.
- Added a serial adapter, per-turn capabilities, explicit closure and checks for matching bank and queue receipts. Local PostgreSQL passed 60 focused tests across Control, dialogue, queue and adapter.
- First push 180078a stopped at Ruff formatting in [Actions 49269317376](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49269317376). Reformatted the queue check.
- Wired the existing file softphone through Playwright and private pipes. Ran ten local SIMULATED calls, including a callback held until hang-up. Checked the console timeline against each acknowledged call. Replaced the preview label, recaptured and checked all 182 image widths.
- [Actions 49270096952](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49270096952) passed at 777376c. Added the console reference to the export, serialized the browser bridge and exercised lockout and masked entry. The final capture supersedes the first set.
- Local PostgreSQL passed Ruff, 94 Python tests, seven standalone browser tests and all eleven integrated replays. Checked the 196 final JPEG dimensions and reran without capture against the committed trace. The completion message records the final tip and run.

## Reproduction and trust boundary

Follow [README](../../README.md#local-integrated-replay--simulated). The [Python harness](../../scripts/integration.py)
owns a fresh schema, random signing key, synthetic inputs and fault settings. The [browser driver](../../scripts/integration.js)
launches the approved offline softphone and the existing loopback console. Every attempt gets a fresh
page, call UUID and [Session adapter](../../control/local.py). The agent sees only transferred calls.
The existing console remains unchanged. The harness opens it on the same database and verifies the
BV reference, rendered event count and the complete snapshot timeline against the redacted export.

The local driver is trusted. It receives a temporary synthetic demo code over a private pipe and exercises
the visible keypad. The verifier alone checks the submitted digits. No credential file is written.
The page holds masked entry in memory, clears it on submission or disconnect and stops capture for
verification and confirmation. The existing audio transport disables tracks and disconnects analysis.
The tests inspect the synthetic track and release it at hang-up. No live STT, model, external queue,
telephony or deployment. Headless replay uses a test tone. Headed mode uses the local stock greeting.
Subsequent replies are text. The automated harness has no free-form caller input.

A per-call lock and rotating opaque cursor serialize callbacks. The adapter owns identity, proof and
the request binding. Dialogue receives only the readback fields. Correction, cancellation and hang-up
invalidate pending authorization. Closure also deletes the verification session. Control checks receipt,
action and card state before returning APPLIED. Transfer acknowledgement requires a committed receipt
for that call, team and offer. Retry reuses the ticket. This is a trusted local Python process with
fixed handlers, without production process isolation or agent authentication.

## Outcomes

[Redacted UTC traces](05a-traces.json) include a separate synthetic test check of write count and
card state. These checks run after hang-up and never enter the dialogue. The replay compares every
field except wall-clock timestamps across runs. The event stream uses local R references and closed
categories. It excludes raw inputs, reply text, audio, keypad digits, credentials, account balances,
customer IDs and request UUIDs.

| Call | Observed result | Browser evidence |
|---|---|---|
| J1 | Three cited comparison passages and dated 36-month slab. No verification or earnings estimate. Deposits routes to General under step 05. | [Comparison](05a-screens/390/comparison.jpg) · [Rates](05a-screens/390/rate.jpg) |
| J2 | One failed entry and a successful retry. The Hindi account order survived the switch to English. First label and balance matched the seed. | [Retry](05a-screens/390/retry-hi.jpg) · [Selection](05a-screens/390/accounts.jpg) · [Read](05a-screens/390/balance.jpg) |
| J3 | Separate card kind and duration questions. One confirmed TEMPORARY write. Duplicate callback rejected. | [Readback](05a-screens/360/confirm.jpg) · [Result](05a-screens/1280/blocked.jpg) |
| J4 | BV-27 reached Card Disputes in Hinglish, verification pending. One receipt, zero bank calls. | [Phone](05a-screens/390/dispute-received.jpg) · [Console](05a-screens/1440/console-J4.jpg) |
| J5 | Fraud offer. Forced BlockCard and ReadFullPan each denied unverified. No bank calls. Card remained UNBLOCKED. | [Refusal](05a-screens/390/refusal.jpg) |
| J6 before commit | One attempt, same-request reconciliation returned NOT_APPLIED and UNBLOCKED. No write. | [Cards offer](05a-screens/390/not-applied.jpg) |
| J6 after commit | One write on a second demo card. RECORDED remains PENDING under the [Control contract](../CONTROL-LAYER.md#sequences). BV-127 first lacked a receipt. One retry yielded a Cards receipt without changing the bank outcome. | [Pending](05a-screens/390/pending.jpg) · [Outage](05a-screens/1024/console-pending.jpg) · [Phone](05a-screens/390/cards-received.jpg) · [Console](05a-screens/1440/console-J6-after.jpg) |

The other four calls hold a callback until after disconnect, correct a readback, cancel by keypad
and trigger three failed attempts. The lockout call follows J3 on the same customer. The earlier
temporary block remains and the lockout call makes no bank call. [Adapter tests](../../tests/test_local.py)
also challenge cross-call cursors, parallel confirmation, unverifiable success and a mismatched receipt.

## Screenshots

Each width has 28 states including idle, greeting, cited answers, verification, masked entry, retry,
lockout, ordered selection, read, two block clarifications, confirmation, cancellation, correction,
outcomes, receipt states, console timelines and hang-up. The capture script checks handset scroll
height and horizontal overflow. No raw caller text appears in the UI.

[360](05a-screens/360/) · [390](05a-screens/390/) · [768](05a-screens/768/) · [1024](05a-screens/1024/) · [1280](05a-screens/1280/) · [1440](05a-screens/1440/) · [1920](05a-screens/1920/)
