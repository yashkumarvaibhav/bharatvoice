# 06a · Local production rehearsal · SIMULATED banking

## Progress

- Started from 889a9be on task/06a-production-local. Reviewed the spec, coverage, hosting advice, 04c/04d and organiser manual. Local work only. No AWS or paid inference.
- Isolating live calls on dedicated PostgreSQL connections. The SIMULATED demo starts with all three switches enabled as in the 04c change-of-mind rehearsal. Each caller gets a distinct principal and private controls, keypad counters, proofs and pending actions. Shared records are read-only product data, write receipts keyed by random request, categorical audit and queue events.
- Built both target platforms with a dedicated BuildKit builder. Cold Compose start as UID 10001 seeded PostgreSQL and loaded the KB and stock voices. The first HTTPS probe caught Caddy directive ordering returning 404 ahead of the proxy. Switched to mutually exclusive handlers and rechecked 200 with the internal CA and 308 from HTTP.
- Added exact origin and Host checks, private socket routing, expiring admission, concurrent call and turn limits, and atomic UTC daily and lifetime reservations. The new SQLite file lives on the state volume, separate from earlier experiments.
- Ported D-020 with local assets and [inert previews](../../scripts/previews.js) generated from the actual softphone and console DOM using a synthetic transfer. The Agent console link targets the preview. No raw screenshots or console API access required. Preserved the disclosure and unfilled benchmark values.
- [Browser run](../../scripts/demo_check.js) covered access denial before microphone capture, concurrent callers, keypad, separate confirmation, a permanent block, reconnection and the limit screen at the local HTTPS edge. See the [contact sheet](06a-sheet.jpg).
