# One-host demo runbook · SIMULATED banking

06a rehearses locally. 06b owns any cloud changes and live provider approval. Keep the checkout, build context, images and database private. Only synthetic scenarios are permitted.

## Free rehearsal

Use a Linux host with Docker Compose v2.20.2 or newer, ports 80 and 443 free, uv, Python 3.12, Node 22 or 24, Chrome, curl and OpenSSL. From the checkout run

```sh
uv sync --locked
npm ci --ignore-scripts --no-audit --no-fund
CAPTURE=1 scripts/demo_check.sh
```

This builds a unique disposable project with fake providers, randomly generated invitation and signing secrets, zero paid allowance and Caddy's internal CA at `https://bharatvoice.localhost`. It verifies the certificate using the project's root and pins the leaf public key in a temporary browser. It never installs a host trust root. The synthetic microphone triggers a fixed permanent block request. The browser must still verify and confirm. On exit the script removes its project volumes and app image. Omit CAPTURE for the single-width check.

For an interactive local session, use an isolated project and the same shell for start and stop. Keep tracing off. Supply a private, randomly generated invitation through your environment. Do not use a real customer credential. For example, with DEMO_ACCESS_CODE already exported

```sh
export COMPOSE_FILE=compose.production.yaml COMPOSE_PROJECT_NAME=bv-local
export SITE=bharatvoice.localhost ISSUER=internal BIND_IP=127.0.0.1
export DEMO_ORIGINS="https://$SITE" SPEECH=fake OPENAI_API_KEY_DEMO=
export DEMO_EXPIRES_AT="$(date -u -d '+1 hour' +%FT%TZ)"
export HMAC_KEY="$(openssl rand -hex 32)" KEYPAD_KEY="$(openssl rand -hex 32)"
docker compose up --build -d --wait
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./local-demo.crt
curl --cacert ./local-demo.crt "https://$SITE/healthz"
```

Use that public CA only in a disposable browser profile. Discard the profile and local certificate when finished. Never copy the CA key. The automated test avoids manual trust entirely.

## Production inputs for 06b

The owner adds an **A record** for `bharatvoice.yashkumarvaibhav.in` pointing to the approved instance's public IPv4. Keep DNS direct, with no stale AAAA record. Update the A record whenever the address changes. Use the default site and ACME issuer for Let's Encrypt. The public URL is `https://bharatvoice.yashkumarvaibhav.in/`. No DNS, certificate issuance or AWS changes are part of 06a.

Use a fresh shell on the single Mumbai t4g.small. Use the organiser manual before acting. M-01–04 cover SSO with the aureka profile, TeamDeveloper and the least-privilege instance role. M-05–08 cover region, restrictions and instance family. M-09–16 cover budget checks, explicit IP approval, shutdown, infrastructure as code, Owner=yashkumarvaibhav and Project=GitBooster tags and 3–7 day log retention. Use encrypted storage, SSM SecureString injection, restricted ingress, Session Manager and synthetic inputs under M-17–20. Follow M-22–25 for escalation, export and final cleanup.

Inject secrets into the app environment at runtime through the 06b launcher. No build args, command-line values, shell history, environment dumps or printed Compose configuration. Restrict Docker access as privileged. Persistent state and certificates must remain on the same encrypted disk across replacements.

| Variable | Value or default |
|---|---|
| HMAC_KEY, KEYPAD_KEY | Required independent random keys of at least 32 bytes each for private Control |
| DEMO_ACCESS_CODE | Required high-entropy invitation, e.g. 20 random bytes encoded as hex. Send privately in the submission. Rotate by replacing the app |
| DEMO_EXPIRES_AT | Required ISO 8601 timestamp with offset or Z. The deadline also terminates open calls |
| SPEECH | `fake` by default. Set `openai` only after approval for live speech and cascade proposals |
| OPENAI_API_KEY_DEMO | Required only for OpenAI. Leave unset with fakes. No laptop file fallback in the hosted app |
| DAILY_CENTS, TOTAL_CENTS | Integer USD cents. Both default to zero. Set approved caps before live use, daily ≤ cumulative. UTC day boundary |
| DEMO_SECONDS, DEMO_TURNS, DEMO_CONCURRENCY | Positive integers, defaults 300, 24, 2. Each speech onset including interruptions, repeated greeting, keypad submission or handoff action consumes a turn. First greeting is free of the turn count |
| DEMO_ORIGINS | Comma-separated exact HTTPS origins, no paths or trailing slash. Defaults to the public origin. Host and port must also match |
| SITE, ISSUER, BIND_IP | Defaults `bharatvoice.yashkumarvaibhav.in`, `acme`, `0.0.0.0`. Override together with DEMO_ORIGINS for local use |
| DATABASE_URL | Set by Compose for the demo role and shared Unix socket. The database has no network interface for clients |

## Start, verify and stop

Run from the private checkout with the inputs above. Keep the project name stable. The build uses the host architecture. For a two-platform offline build on a compatible builder use `docker buildx build --platform linux/amd64,linux/arm64 --output type=oci,dest=/tmp/bv-images.tar .` and protect the archive.

```sh
export COMPOSE_FILE=compose.production.yaml COMPOSE_PROJECT_NAME=bharatvoice
docker compose up --build -d --wait --wait-timeout 180
docker compose ps
curl -fsS https://bharatvoice.yashkumarvaibhav.in/healthz
docker compose exec -T db psql -U demo -d demo -Atc 'SELECT count(*) FROM bank_transaction'
docker compose exec -T app python -c 'import sqlite3; print(sqlite3.connect("file:/state/demo.sqlite3?mode=ro",uri=True).execute("SELECT day,stage,count(*),sum(cost) FROM charges GROUP BY day,stage").fetchall())'
```

Expect a healthy app, JSON with status ok and bank SIMULATED, and 1742 transactions. Startup validates the organiser workbook, provisions the verifier on first seed and checks the approved KB digest and stock speech library. A healthy service does not guarantee an unexpired invitation, provider availability or remaining allowance.

- Caddy alone publishes TCP 80 and 443. HTTP redirects to HTTPS. HTTPS forwards only public routes to app port 8000, including WSS /call. Keep both app ports unpublished. Use a single app process and replica for the admission counter.
- For private access get the current bridge IP with `docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$(docker compose ps -q app)"`. In 06b use Session Manager remote-host forwarding from the instance to **that IP on 8011**, with laptop port 8011. Open `http://127.0.0.1:8011/` for the console. The same listener handles /internal/calls. Never publish 8011 or forward the database. The agent cookie only distinguishes simulated agents.
- The invitation goes in the softphone before microphone permission. Keypad verification is separate. Give judges the first synthetic entry from the private verifier file via an approved private channel. To retrieve for controlled use, copy with `(umask 077 && docker compose cp app:/state/.demo-codes.json .demo-codes.json)` into a private directory. Never display or log its contents. If lost, rotate with `docker compose exec -T -w /state app python -m bank.seed --rotate-demo` between sessions and replace the private copy.
- End calls and use `docker compose stop` between windows. Resume with the same environment and `docker compose up -d --wait`. Use `docker compose down` to remove services while preserving volumes. Never use `down -v` during the demo period. Preserve dbdata, state, certs and config together. Deleting state or changing project names can reset the budget. Final teardown and billing verification belong to 06b and the owner.

## Data and cost boundaries

Every socket has a fresh SIMULATED identity and private PostgreSQL temporary tables. The verifier digest is copied from the first seed. All debit switches start enabled for the change-of-mind demo. Hang-up discards proofs, pending actions and control changes. Only synthetic bank rows, scoped write receipts, categorical audit and queue events, verifier material, certificates and cost metadata persist. There is no application audio or transcript archive. OpenAI receives microphone audio including unsolicited speech, redacted proposal inputs and trusted reply text in paid mode. Provider retention is outside this app's control.

The single SQLite ledger reserves before provider requests, in integer nanodollars. It retains failed and uncertain charges. See the [04c rate assumptions](reports/04c-latency-cascade.md#provider-preflight). Model usage settles against a conservative token bound. Recognition reserves 31 seconds per stream and synthesis reserves by character, including prefetch. Caps apply to this app's reservations. Recheck rates before paid operation and keep the provider project exclusive. A quota or session limit ends the call with a friendly message. Other failures offer reconnect. Reconnecting always starts unverified.
