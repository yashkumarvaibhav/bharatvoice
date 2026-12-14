# 03 Control layer

## Progress

- Read the step 01 handoff and checked the branch against main at d4fb215.
- Added SIMULATED keypad provisioning and persistent session, confirmation, write and append-only audit storage. The first five workbook rows cover J2 and J3. Reseeding preserves credentials unless explicitly rotated.
- The bootstrap rollback test uses an isolated schema because PostgreSQL does not resolve trigger functions via the implicit temporary search path.
- First push 166e2b2 passed CI [49236244686](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49236244686). Implemented owner-scoped projections, explicit gaps and locked debit changes with before/after receipts.
- Bank commit 6f7df6c passed CI [49236480438](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49236480438). Gated the internal HTTP routes, added per-call serialization and exercised concurrent confirmation, session replacement, hostile inputs and lost replies on local PostgreSQL 16.
- CI [49236886089](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49236886089) flagged TRY004 at 0cc4913. Corrected the missing-response exception and added seeded projections. CI [49237042562](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49237042562) passed at de19977.
- Replayed all 139 auth-required annotations twice. See the [per-turn results](03-policy-cases.md). Checked demo rotation, file permissions and the application import boundary.
