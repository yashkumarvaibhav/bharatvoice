# 06a · Local production rehearsal · SIMULATED banking

## Progress

- Started from 889a9be on task/06a-production-local. Reviewed the spec, coverage, hosting advice, 04c/04d and organiser manual. Local work only. No AWS or paid inference.
- Isolating live calls on dedicated PostgreSQL connections. The SIMULATED demo starts with all three switches enabled as in the 04c change-of-mind rehearsal. Each caller gets a distinct principal and private controls, keypad counters, proofs and pending actions. Shared records are read-only product data, write receipts keyed by random request, categorical audit and queue events.
- Built both target platforms with a dedicated BuildKit builder. Cold Compose start as UID 10001 seeded PostgreSQL and loaded the KB and stock voices. The first HTTPS probe caught Caddy directive ordering returning 404 ahead of the proxy. Switched to mutually exclusive handlers and rechecked 200 with the internal CA and 308 from HTTP.
- Added exact origin and Host checks, private socket routing, expiring admission, concurrent call and turn limits, and atomic UTC daily and lifetime reservations. The new SQLite file lives on the state volume, separate from earlier experiments.
- Ported D-020 with local assets and [inert previews](../../scripts/previews.js) generated from the actual softphone and console DOM using a synthetic transfer. The Agent console link targets the preview. No raw screenshots or console API access required. Preserved the disclosure and unfilled benchmark values.
- [Browser run](../../scripts/demo_check.js) covered access denial before microphone capture, concurrent callers, keypad, separate confirmation, a permanent block, reconnection and the limit screen at the local HTTPS edge. See the [contact sheet](06a-sheet.jpg).
- Rebuilt the app index for linux/amd64 and linux/arm64. Booted the ARM64 app under local BuildKit QEMU with native PostgreSQL and Caddy. The 390 px browser rehearsal passed through HTTPS and WSS with three independent confirmed SIMULATED writes. Native ARM hardware and public DNS are 06b checks.

- Recreated the native app container while retaining its volumes. A synthetic one-cent reservation remained, and the ledger denied a further nanodollar. Verified a private Control denial and rejection of an untrusted Host. Repeated the 390 px call on the rebuilt container.

## Verification

| Check | Local evidence |
|---|---|
| Local regression | `DATABASE_URL=postgresql:///postgres make test` passed lint, formatting and 171 tests. `npm test` passed all seven browser tests. Python 3.12 reports the existing audioop deprecation |
| Cold build | `docker buildx build --builder bv06a-cross --platform linux/arm64,linux/amd64 -t bv06a:final --load .` produced both platforms. Verified UID 10001, the workbook and KB as the only data files and empty /state before startup. No env file, model weights, recordings or SQLite files in the image |
| AMD64 production stack | `CAPTURE=1 scripts/demo_check.sh` passed at 360, 390, 768, 1024, 1280, 1440 and 1920. Verified internal CA, redirect, same-origin WSS, denied origins, private console and queue reachable only on the private listener, public 404s and no published app or database ports |
| Session isolation | Two concurrent customers at 390 px confirmed the same permanent block independently. A third was refused before capture. Reconnect required a fresh invitation, verification and confirmation. The next speech onset after the three-turn test allowance ended capture. [Policy and admission tests](../../tests/test_demo.py) also exercise stale cursors, foreign proofs, expired verification, invitation expiry and concurrent reservations |
| Persistence | After app restart, health returned ok. PostgreSQL retained 1742 transactions, 15 permanent-block receipts from the seven-width run and zero verified calls |
| Logs and secrets | The disposable test checks service logs for its random signing keys, invitation, keypad values and fake utterance. The hosted loader rejects missing runtime credentials. No AWS, SSM, public ACME or paid provider calls. The optional live sample was skipped |
| UI evidence | Eleven JPEGs per width, including the full landing page and limit state, in the private CI artifact `screens-<sha>`. Run `uv run --frozen python -m scripts.demo_sheet` with DejaVu Sans after capture for the selected viewport crops. Refresh the inert HTML using `node scripts/previews.js` |

## Scope and handoff

See [DEPLOY](../DEPLOY.md) for DNS, environment, ports, start, stop and private forwarding. The development Compose file keeps its original internal API command. The hosted image installs only the locked OpenAI transport dependencies and eSpeak NG. The separate 04c/04d replay harness still uses its disposable database for out-of-band inspection of pending actions.

The fake recogniser ignores audio content and always proposes the same SIMULATED action. These checks cover transport and controls. They provide no new speech quality or latency measurements. The OpenAI ledger measures reservations under the existing pricing assumptions. Actual provider invoices may differ. Keep one worker, one replica and the named state volume. A fixed invitation grants demo access until expiry. It does not establish customer identity. A lost connection always starts a new demo.
