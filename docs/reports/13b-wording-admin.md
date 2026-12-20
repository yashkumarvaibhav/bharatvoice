# 13b · Judge access and SIMULATED video calls

## Progress

- Kept `cefa3c1` for callers whose mobile is unregistered.
- Added conditional Basic-authenticated access on the public phone socket at
  `/admin/`. The console stays on the private socket. The existing read-only
  viewer serves relative resources and rechecks its key on every request.
- Passed the demo, records and deploy test modules against disposable PostgreSQL 16
  (37 tests) and validated the Caddy configuration with an internal issuer.
  The HTTPS rehearsal also exercises the redirect and nested routes.
- No AWS changes or deployment. The orchestrator supplies the optional
  `/bharatvoice/admin-key` separately.

## Guest wording on the product path

The first typed rehearsal reached the correct `PUBLIC_ONLY` decision but the
conversation planner replaced its reply with “I can't confirm that part
(balance enquiry). Would you like help from Accounts & Deposits?” The planner
now preserves the original General offer on a single protected request,
including the registered-mobile instruction from `cefa3c1`. Verification,
routing of mixed requests and transfer consent are unchanged. A mocked writer
regression and a second OpenAI rehearsal both reached the instruction.
