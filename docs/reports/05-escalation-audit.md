# 05 Escalation and audit

## Progress

- Checked the approved console, step 03–04 contracts and five teams at f3aa5ca.
- Added SIMULATED durable requests, separate queue receipts, assignment and SQL journey views. The trusted adapter records closed categories only.
- CI 49263451670 caught a foreign-key check preceding the audit trigger. The rollback-only test now challenges the trigger with cascading truncation as well as update and delete.
- Replayed a lost bank reply through Control and an unavailable queue through retry. Added a dedicated local agent server, D6 export and SQL reconciliation tests.
- [CI 49264016176](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49264016176) passed at 7f7e1c6. Added disconnected storage, malformed receipt and routing cases. Local PostgreSQL 16 `make test` passed Ruff and 91 tests. `npm test` passed seven tests.
- Captured 112 PNGs from Chrome and verified their widths and integrity. The completion message records the exact final branch SHA and Actions run.

## SIMULATED queue and trust boundary

Follow the [README replay](https://github.com/yashkumarvaibhav/bharatvoice/blob/094243f95013ae2ffda81632e108d696b5669626/README.md#agent-console-and-d6--simulated). The [adapter](../../control/queue.py)
takes a trusted call UUID and a closed reply category. It persists language, reason and decision events.
Reply text, citations, keypad data, customer identifiers and signatures are excluded. The console replaces
the mock quote with a fixed next step. Verification describes the session at request time and conveys no bank authority.

| Dialogue queue | Team |
|---|---|
| Cards, Loans, Fraud | Same named team |
| Card Disputes, Payment Disputes | Card Disputes |
| Accounts, Payments, Deposits, Customer Support, General | General |

One accepted offer ends the automated journey. The current offer event must belong to the call.
A call lock and unique call key serialize creation, invalidate pending confirmation and preserve the original
ticket. A second transaction commits the receipt and acknowledgement event together. Retries recover that receipt.
Missing responses stay pending even if delivery committed. A failed store before creation requires resubmission
from the trusted adapter. No background delivery worker runs. A row lock protects assignment and owner-only return.
Tests cover duplicate delivery, reconnect, competing claims, stale offers, outages, redaction and cross-call separation.

The local server reads all SIMULATED tickets and their ordered timelines in one consistent snapshot.
The browser cookie identifies a demo agent across refreshes. It provides no production authentication.
There is no live audio bridge, external queue, deployed access control or agent case closure.

## Evidence

The [D6 sample](05-d6.json) has 26 UTC events. R1 links the original debit request to the timeout
and RECORDED reconciliation. Control keeps the outcome PENDING. R2 links both delivery attempts to
one ticket. R3 marks the separate Cards acknowledgement. [Replay](../../scripts/queue_demo.py)
uses a fresh schema and normalizes identifiers in encounter order. The [test](../../tests/test_console.py)
compares every field except runtime timestamps.

[SQL views](../../db/schema.sql) count one observed call under its final language and reason.
A transfer remains unresolved after receipt or assignment. Otherwise the final read, answer, applied change
or cancellation closes the journey. Clarifications count dialogue questions. High friction means at least
two clarifications, explicit repeated confusion, failed verification, an error or repeated delivery.
Audio latency is NULL. Containment and audio timing remain unmeasured.

| Synthetic replay | Calls | Unresolved | High friction | Clarifications |
|---|---:|---:|---:|---:|
| English | 4 | 4 | 2 | 0 |
| Hindi | 1 | 1 | 0 | 0 |
| Hinglish | 2 | 2 | 1 | 1 |

The three friction reasons are an unconfirmed card change, service unavailability and repeated confusion.
Six receipts and one pending request appear in the queue. These are selected examples for review.

[Capture script](../../scripts/capture_console.js) checks 16 states at
[360](05-sheet.jpg), [390](05-sheet.jpg), [768](05-sheet.jpg),
[1024](05-sheet.jpg), [1280](05-sheet.jpg), [1440](05-sheet.jpg) and [1920](05-sheet.jpg).
Queue, team details, assignment, reload, competing ownership, conflict, release, reconciliation,
pending and analytics use the replay database. The harness aborts a fetch for offline recovery and
supplies an empty response for both empty views. It checks overflow and external requests.
The approved console and shared CSS use local fonts. The header omits mock navigation to unrelated pages.


Full screenshots: GitHub Actions artifact `screens-<sha>` of each CI run (kept 30 days); this report links the contact sheet (D-036).
