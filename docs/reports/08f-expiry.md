# 08f · SIMULATED demo invitation expiry

## Progress

Added a UTC deadline to the one-use deployment window. The CLI checks the date before
identity lookup. The launcher consumes it alongside the approved caps on each redeploy.
An independent restart keeps the original two-hour default. App checks are unchanged.

Offline tests in `tests/test_deploy.py` freeze the clock, mock host operations and
exercise the rendered window and expiry shell fragments in a temporary directory.
No live deployment or provider calls were made.
