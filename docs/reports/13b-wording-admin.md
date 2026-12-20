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
