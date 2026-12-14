# 03 Control layer

## Progress

- Read the step 01 handoff and checked the branch against main at d4fb215.
- Added SIMULATED keypad provisioning and persistent session, confirmation, write and append-only audit storage. The first five workbook rows cover J2 and J3. Reseeding preserves credentials unless explicitly rotated.
- The bootstrap rollback test uses an isolated schema because PostgreSQL does not resolve trigger functions via the implicit temporary search path.
- First push 166e2b2 passed CI [49236244686](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49236244686). Implemented owner-scoped projections, explicit gaps and locked debit changes with before/after receipts.
- Bank commit 6f7df6c passed CI [49236480438](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49236480438). Gated the internal HTTP routes, added per-call serialization and exercised concurrent confirmation, session replacement, hostile inputs and lost replies on local PostgreSQL 16.
- CI [49236886089](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49236886089) flagged TRY004 at 0cc4913. Corrected the missing-response exception and added seeded projections. CI [49237042562](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49237042562) passed at de19977.
- Replayed all 139 auth-required annotations twice. See the [per-turn results](03-policy-cases.md). Checked demo rotation, file permissions and the application import boundary.
- Fixture commit ecb005a passed CI [49237376315](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49237376315). Added audit coverage for denied keypad channels and masked HTTP error handling.
- Local PostgreSQL 16 `make test` passed Ruff and 49 tests. A disposable Compose build seeded a fresh volume, served SIMULATED health, verified a keypad entry and returned CHOOSE_ACCOUNT. The first probe reached the container during seed and was reset. The successful rerun waited for readiness. Removed the disposable project and volumes.

## Coverage and decisions

The [service contract](../CONTROL-LAYER.md) covers J2, J3, J5 and J6. No T4 controls were cut. Each debit card belongs to a customer. Product candidates remain ambiguous without an account crosswalk. Reversal requires a confirmed temporary block and a separately confirmed unblock. This extends the original TC5.07 annotation. Following the step prompt, even a reconciled committed timeout returns PENDING. Concurrent delivery produced one receipt and one rejected confirmation.

Use `uv run --frozen pytest -q tests/test_policy_cases.py` with an isolated DATABASE_URL to reproduce the table. Set UPDATE_POLICY_CASES=1 only for an intentional refresh and inspect the diff. All 139 auth-required annotations ran with and without a signature. The first pass made zero bank calls. Four cancellation turns could stop pending work immediately. The verified pass returned 26 OK, 31 PARTIAL, 65 DATA_GAP, four NOT_FOUND, five CLARIFY, four CONFIRM_REQUIRED and four CANCELLED. Neither pass confirmed a write.

These results concern the first demo customer, with a synthetic first-account selection when asked and a 15 July 2026 reference date for relative windows. They measure data coverage, independent of speech and intent recognition. The underlying workbook lacks ledger distinctions, itemised FD and loan contracts and complete transaction history. Absent labels never fall back to another holding. The standalone MTH.03 requires card clarification. The numbered TC5 debit context resolves the card kind.

## Handoff

Start with the [README](../../README.md). The local HMAC and separate keypad channel keys have no runtime defaults. The database and Python runtime remain trusted. Deployment isolation, encryption, physical retention, upstream unsolicited-secret filtering, dialogue, queues and console reporting remain later work. No voice, model, UI or cloud changes.

The completion message records the final push's exact SHA and [branch CI run](https://github.com/yashkumarvaibhav/bharatvoice/actions/workflows/ci.yml?query=branch%3Atask%2F03-control-layer).
