# 03 Control layer

## Progress

- Read the step 01 handoff and checked the branch against main at d4fb215.
- Added SIMULATED keypad provisioning and persistent session, confirmation, write and append-only audit storage. The first five workbook rows cover J2 and J3. Reseeding preserves credentials unless explicitly rotated.
- The bootstrap rollback test uses an isolated schema because PostgreSQL does not resolve trigger functions via the implicit temporary search path.
- First push 166e2b2 passed CI [49236244686](https://github.com/yashkumarvaibhav/bharatvoice/actions/runs/49236244686). Implemented owner-scoped projections, explicit gaps and locked debit changes with before/after receipts.
