# One-host demo runbook · SIMULATED banking

Registered callers can enter a six-digit [SIMULATED SMS challenge](reports/13a-otp.md) on the keypad. The same browser displays it. The challenge expires after five minutes and shares the three-attempt limit with the legacy operator code. A guest receives no challenge. [Judge access](reports/13b-wording-admin.md) is separate and read-only.

The source is public. Keep the runtime checkout, credentials, images and database private.

## 06c · Owner and orchestrator redeploy

Use the reviewed, pushed commit on the laptop. No CloudFormation update or new host is needed.
The existing instance retains its original user data. Starting EC2 directly can still launch the
legacy build with the old allowance before the first SSM update. Keep invitations private and
withdraw access during migration. If previously shared, rotate the invitation while stopped
using the instructions below before starting. Confirm backup and compatibility of the retained
PostgreSQL 16 volume before the first move from Alpine to pgvector. Preserve all volumes.

### Install provider keys once or rotate them

Use the existing Mumbai TeamDeveloper SSO profile with CLI history disabled. The two mode-600
owner files under `~/.config/aureka/` must each contain just the named assignment, on one line.
Use a private editor or secret manager. Never paste values into a command.

| Owner file | Assignment | Standard SecureString |
|---|---|---|
| gnani-api-key.env | GNANI_API_KEY | /bharatvoice/gnani-api-key |
| meta-model-api-key.env | META_MODEL_API_KEY | /bharatvoice/meta-model-api-key |

```bash
set +x
export AWS_PROFILE=aureka AWS_REGION=ap-south-1 AWS_PAGER=''
aws sso login --profile aureka
python3 infra/demo.py status
# With the host stopped and both provider uploads approved
python3 infra/provision.py providers
```

This calls `aws ssm put-parameter --type SecureString --tier Standard --name /bharatvoice/<name> --value file:///dev/shm/…/<name>`
for each raw value using private temporary files, the project tags on create and `--overwrite`
on an existing SecureString. The temporary directory is removed on exit. Existing OpenAI demo,
invitation and control parameters stay in place. The instance role decrypts all three provider
keys after the build. Only the app service receives them. Keep Docker access privileged.
The original five-parameter teardown leaves these two separately managed keys in place.
Include both in owner-approved final retirement.

### Optional judge access to SIMULATED records

The boot script reads the optional SecureString `/bharatvoice/admin-key` into
`BV_ADMIN_KEY` for the app only. Use a separate random password of at least 32
characters, distinct from the invitation and both control keys. With no valid
key at startup, `/admin/` returns 404. With a key, open `https://<site>/admin/`
in a private window and sign in as `admin` on the HTTPS form. Use **Sign out** to revoke the session.
Sessions expire after ten minutes and app restarts invalidate them. This read-only viewer has separate
access from the phone invitation and remains available after invitation expiry
while the app runs. The agent console remains private.

### Start, smoke and stop

From a clean checkout at the approved SHA, check the current lifetime ledger before setting
the caps. The owner must supply whole USD cents with 0 ≤ daily ≤ total ≤ 100000.
Total includes all previous windows on this volume. The daily limit uses UTC.
Plain `python3 infra/demo.py up` uses 0/0, enabling health checks but refusing paid calls.
For a live window run the following in Bash with the approved shell variables set.
The first live start on an unindexed volume also needs explicit approval for embedding costs.
Add `--index-kb` only for that approved build. It uses the same demo key and ledger and skips
an unchanged index. A missing or stale index blocks positive-cap startup before Caddy.

```bash
git rev-parse HEAD
python3 infra/demo.py up --daily-cents "${DAILY_CENTS:?owner approval required}" \
  --total-cents "${TOTAL_CENTS:?owner approval required}" --index-kb
# On later windows with a current index use the same up command without --index-kb.
curl -fsS --resolve bharatvoice.yashkumarvaibhav.in:443:3.109.250.178 \
  https://bharatvoice.yashkumarvaibhav.in/healthz
curl -fsS https://bharatvoice.yashkumarvaibhav.in/healthz
curl -fsS https://bharatvoice.yashkumarvaibhav.in/softphone -o /dev/null
python3 infra/demo.py status
# Only during an approved live window, check a synthetic call in /softphone.
# End the call, check the ledger, then stop even if any check failed.
python3 infra/demo.py status
python3 infra/demo.py down
python3 infra/demo.py status
```

For judging, append `--expires-at 2027-01-31T18:29:59Z` to `up` with a future UTC time
at most 60 days away. Each `up` replaces the invitation expiry even on a running host.
Omitting the flag or restarting the service independently restores two hours from boot.

`up` interrupts active calls. It sends the nonsecret launcher from the committed stack template
over SSM, fetches the pinned public Git commit over HTTPS, rebuilds before decrypting credentials,
enables vector in the demo database and recreates the app with Gnani speech and the configured
invitation. It checks the revision, running image, required key presence, caps and public health.
The root-only window file under /run is consumed once. An ordinary subsequent service start
defaults to zero. A failed start may leave EC2 running. Always run `down` and verify stopped.
Do not rerun the initial provisioning command on this host.

## D-063 public KB index

Use [the ingestion and call pipeline](ARCHITECTURE.md) for compact retrieval, Luna and Ember failover. Both Compose files and CI use `pgvector/pgvector:pg16`. The Python image includes the approved passages, index job and DDL. It excludes historical compiled facts and local vector archives. No new cloud service is required.

For a fresh volume, the PostgreSQL initialization scripts enable `vector` in the target database. On an existing PostgreSQL 16 volume, back up first, check compatibility with the new image and have the database administrator run `CREATE EXTENSION IF NOT EXISTS vector;` once in the application database. The normal app role needs no superuser privileges. Use a schema owner to run the index build.

Run the following from the checkout with `DATABASE_URL` set to the same database as the app and the development project key supplied in `OPENAI_API_KEY` by the environment. Keep secrets out of source, terminal history and logs. Indexing incurs embedding costs on a new version. The indexer uses the shared step ledger under the invoking user's home. The hosted speech runtime has its own existing cap.

```sh
uv run --frozen python -m scripts.index_kb
psql "$DATABASE_URL" -c 'SELECT kb_hash, count(*), min(vector_dims(embedding)) FROM kb_chunk GROUP BY kb_hash'
```

For the socket-only Compose network, run `docker compose exec -T -e OPENAI_API_KEY app python -m scripts.index_kb` with the same Compose file and project as the running stack. Pass the environment name only. The index job is explicit so an app restart or CI run cannot initiate a paid rebuild. Keep traffic off the new release until the hash and row count match. The unchanged build should report zero indexed rows.

When the organiser publishes a new corpus, review the passages and the verified menu together, update their pinned hashes and rebuild the image. Reindex before switching traffic and restart workers to refresh their in-memory sections and audio. During rollback use the matching image and rebuild its index. A mismatched hash yields no retrieved evidence. The fixed journeys, core and safe handoffs remain available.

## Hosted demo · 06b

[Public landing](https://bharatvoice.yashkumarvaibhav.in/) · [Softphone](https://bharatvoice.yashkumarvaibhav.in/softphone) · [Deployment evidence and exceptions](reports/06b-aws-deploy.md)

Use synthetic scenarios only. The instance normally stays **stopped**. Starting it spends AWS credit. See the 06c window controls above for provider allowances. Check approval before any new paid session. Stopping the host preserves the encrypted database, ledger and certificate. EBS and the retained public IPv4 still incur charges.

### Closed start and private console

From the repository root use Python 3.12, curl, AWS CLI v2 with the existing Mumbai TeamDeveloper SSO profile and the [Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/install-plugin-debian-and-ubuntu.html). Keep shell tracing and CLI history off. Run each command when needed.

```sh
export AWS_PROFILE=aureka AWS_REGION=ap-south-1
aws sso login --profile aureka
python3 infra/demo.py status
python3 infra/demo.py up
python3 infra/demo.py console
```

Status reports the EC2 state and delayed Team-Budget-100USD actual. While online it also reads the shared ledger by UTC day and stage in nanodollars. Divide the sum of the fourth column by 1,000,000,000 for USD reserved. The helper verifies the configured team account and the tagged stack. Start waits for SSM, the systemd service, app health and certificate-verified HTTPS at the retained IP. It warns separately if the laptop resolver disagrees. A failed check can leave the host running. Use the stop command below even after a failed start.

Leave the console command running. Visit **http://127.0.0.1:8011/** on the laptop. The Session Manager tunnel targets the app's current Docker bridge address on 8011. Ctrl+C closes it. Reopen after replacing the app. Keep the console and internal API private. Enter the invitation from the owner's mode-600 file through the phone's access field. Never enter the invitation as a verification code. SIMULATED keypad verification and action confirmation are separate steps. On disconnect start a new call and verify again.

```sh
python3 infra/demo.py down
python3 infra/demo.py status
```

### DNS and TLS

Use a direct A record for `bharatvoice.yashkumarvaibhav.in` at `3.109.250.178` with no stale AAAA. Caddy retries ACME while the service runs. Use the trailing dot for DNS checks to prevent search suffix expansion. Check both the laptop resolver and the verified HTTPS endpoint before sharing the URL.

```sh
dig +short bharatvoice.yashkumarvaibhav.in. A
dig +short bharatvoice.yashkumarvaibhav.in. AAAA
curl -fsS https://bharatvoice.yashkumarvaibhav.in/healthz
curl -fsS --resolve bharatvoice.yashkumarvaibhav.in:443:3.109.250.178 https://bharatvoice.yashkumarvaibhav.in/healthz
```

A successful pinned check proves the public server and certificate. Ordinary visitors still need working DNS. Never disable certificate checks.

### Rotate the invitation

Between windows, stop the instance first. The helper replaces only the invitation SecureString using a memory-backed file and writes a new mode-600 `~/.config/aureka/demo-access-code.env`. The next start injects it into the replacement app. The ledger and verifier are independent. Avoid printing the file or putting the value in a URL.

```sh
python3 infra/demo.py down
python3 infra/provision.py rotate
# At the next approved demo window
python3 infra/demo.py up
```

### Teardown

Preview only with `python3 infra/demo.py teardown`. The default path performs read-only checks. **Irreversible** final cleanup requires separate owner approval. Export evidence first. After the separate 06c provider cleanup, the execution command removes the stack including the encrypted root volume, waits for deletion, deletes the five named SecureStrings and releases the approved EIP. Then revoke the matching GitHub deploy key, retire the owner's DNS record and invitation, and verify billing again the next day. The commands below document that future operation.

```sh
python3 infra/demo.py down
python3 infra/demo.py teardown --execute
gh api --method DELETE repos/yashkumarvaibhav/bharatvoice/keys/173252017
aws budgets describe-budget --account-id "$(aws sts get-caller-identity --query Account --output text)" --budget-name Team-Budget-100USD --query Budget.CalculatedSpend
```

### Historical 06b initial deployment record

Historical commands only. The current bootstrap uses public HTTPS and requires both additional provider keys. Do not reprovision an existing stack. The read-only deploy key was registered with gh. Its private half was uploaded through tmpfs to SecureString. The EC2 role reads the key into a short-lived SSH agent for **outbound Git only** with a [pinned GitHub host key](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints). No inbound SSH. A sparse clone fetches the reviewed runtime files at one revision. On each boot systemd starts Docker and refreshes environment values from SSM. A push alone does not update the checkout. See the report for first-boot fixes and post-create tags.

```sh
python3 infra/provision.py provision
aws cloudformation validate-template --template-body file://infra/stack.yaml
aws cloudformation create-stack --stack-name bharatvoice-demo \
  --template-body file://infra/stack.yaml --capabilities CAPABILITY_IAM \
  --parameters ParameterKey=Revision,ParameterValue=f4aca1f9cc7775c843ed27fc8c40b09fa6d5c8ea \
    ParameterKey=Vpc,ParameterValue=vpc-0bce720562ed03fbf \
    ParameterKey=Subnet,ParameterValue=subnet-05408a83e2e61ea6a \
  --tags Key=Owner,Value=yashkumarvaibhav Key=Project,Value=GitBooster Key=App,Value=bharatvoice
aws cloudformation wait stack-create-complete --stack-name bharatvoice-demo
```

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
export DEMO_ORIGINS="https://$SITE" SPEECH=fake OPENAI_API_KEY_DEMO= GNANI_API_KEY= META_MODEL_API_KEY=
export DEMO_EXPIRES_AT="$(date -u -d '+1 hour' +%FT%TZ)"
export HMAC_KEY="$(openssl rand -hex 32)" KEYPAD_KEY="$(openssl rand -hex 32)"
docker compose up --build -d --wait
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./local-demo.crt
curl --cacert ./local-demo.crt "https://$SITE/healthz"
```

Use that public CA only in a disposable browser profile. Open `https://bharatvoice.localhost/softphone` and enter the invitation and a synthetic mobile on the separate caller keypad. See the [SIMULATED operator guide](reports/12d-caller.md) for matching credentials and the local bank viewer. Run `docker compose down` in the same shell after this local session. Discard the profile and local certificate when finished. Never copy the CA key. The automated test avoids manual trust entirely.

## Production environment reference

Use the laptop commands above for the Mumbai host. Review the organiser manual before any AWS action. The [06b report](reports/06b-aws-deploy.md) maps the deployment to the applicable rules.

Inject secrets into the app environment at runtime through the 06c launcher. No build args, command-line values, shell history, environment dumps or printed Compose configuration. Restrict Docker access as privileged. Persistent state and certificates must remain on the same encrypted disk across replacements.

| Variable | Value or default |
|---|---|
| HMAC_KEY, KEYPAD_KEY | Required independent random keys of at least 32 bytes each for private Control |
| DEMO_ACCESS_CODE | Required high-entropy invitation, e.g. 20 random bytes encoded as hex. Share only through a private channel. Rotate by replacing the app |
| DEMO_EXPIRES_AT | Required ISO 8601 timestamp with offset or Z. The deadline also terminates open calls |
| SPEECH | Compose defaults to `fake`. For approved live operation set `gnani`. With `BV_HOSTED=1`, the old `openai` launch value also selects the D-101 router. Recognition and synthesis use Gnani for English, Hindi and Hinglish, with per-turn OpenAI fallback on error or timeout. |
| GNANI_API_KEY | Required in the runtime environment for hosted live speech. Compose passes it to the app only. A missing or blank value prevents startup. Leave unset with fakes. |
| LOCAL_MONEY_VOICE | This legacy flag does not change protected speech routing. English, Hindi and Hinglish use local Piper, with eSpeak NG for other languages and failures before playback. |
| PIPER_DIR | The image sets `/opt/piper`. Local installation outside Docker defaults to `~/.local/share/bharatvoice/piper`. See [verified files and licences](THIRD-PARTY.md). |
| META_MODEL_API_KEY | Demo SSM SecureString for public answer failover. Leave unset with fakes |
| OPENAI_API_KEY_DEMO | Required for the hosted product writer and OpenAI speech fallback. Leave unset with fakes. No laptop file fallback in the hosted app |
| DAILY_CENTS, TOTAL_CENTS | Integer USD cents. Both default to zero. Set approved caps before live use, daily ≤ cumulative. UTC day boundary |
| DEMO_SECONDS, DEMO_TURNS, DEMO_CONCURRENCY | Positive integers, defaults 300, 24, 2. Each speech onset including interruptions, repeated greeting, keypad submission or handoff action consumes a turn. First greeting is free of the turn count |
| DEMO_ORIGINS | Comma-separated exact HTTPS origins, no paths or trailing slash. Defaults to the public origin. Host and port must also match |
| SITE, ISSUER, BIND_IP | Defaults `bharatvoice.yashkumarvaibhav.in`, `acme`, `0.0.0.0`. Override together with DEMO_ORIGINS for local use |
| DATABASE_URL | Set by Compose for the demo role and shared Unix socket. The database has no network interface for clients |

OpenAI fallback reservations and the writer share `/state/demo.sqlite3` and its daily and lifetime USD caps. All routed speech, including the same OpenAI charges, is recorded in `/state/.local/state/bharatvoice/02d.sqlite3` with the existing 500-credit Gnani ceiling. Preserve the state volume between restarts.

A Gnani startup fills missing public waiting clips in `/state/.local/state/bharatvoice/waiting/`. A full render used 705 characters and 1.269 credits in [12b](reports/12b-voices.md). Removing the volume or changing voices, phrases or format can incur new charges. Unavailable cues stay silent. The Docker build downloads the pinned Piper runtime and voices, verifies each SHA256 and copies them into the read-only app image. Runtime synthesis needs no model download.

## Host internals for a manually configured rehearsal

Run from the private checkout with the inputs above. Keep the project name stable. The build uses the host architecture. To create a two-platform archive on a compatible networked builder use `docker buildx build --platform linux/amd64,linux/arm64 --output type=oci,dest=/tmp/bv-images.tar .` and protect the archive.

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
- The invitation goes in the softphone before microphone permission. Keypad verification is separate. Match the synthetic workbook row to its [private operator entry](reports/12d-caller.md#operator-guide). Give only that entry’s demo credential to its assigned tester through an approved private channel. To retrieve for controlled use, copy with `(umask 077 && docker compose cp app:/state/.demo-codes.json .demo-codes.json)` into a private directory. Never display or log its contents. If lost, rotate with `docker compose exec -T -w /state app python -m bank.seed --rotate-demo` between sessions and replace the private copy.
- End calls and use `docker compose stop` between windows. Resume with the same environment and `docker compose up -d --wait`. Use `docker compose down` to remove services while preserving volumes. Never use `down -v` during the demo period. Preserve dbdata, state, certs and config together. Deleting state or changing project names can reset the budget. Follow the owner-approved final cleanup procedure above.

## Data and cost boundaries

Every socket starts with a new unverified call and one private SIMULATED mobile lookup. Unknown or ambiguous callers can ask public questions and request support. The verifier and lockout are customer-specific. Debit switches start with the workbook values. Hang-up discards proofs and pending actions. Committed card changes persist through reconnect and reseed. Synthetic bank rows, scoped write receipts, categorical audit and queue events, verifier material, certificates, cost metadata and fixed public waiting clips persist. The application keeps no call recordings, protected audio or transcripts. In paid mode, Gnani receives microphone audio including unsolicited speech, plus public reply text and reviewed waiting phrases. OpenAI receives redacted product requests and can receive the microphone audio or public reply text on a speech fallback. On fallback or a parallel backup request, Meta can receive selected public evidence, the filtered question and recent public context. Protected reads use local speech. Provider retention is outside this app's control.

The shared USD ledger reserves before provider requests, in integer nanodollars. Uncertain charges can remain reserved. See the [current writer](../dialogue/cache_writer.py) and [speech assumptions](reports/02d-gnani-speech.md). Model usage settles against a conservative token bound. Recognition reserves 31 seconds per stream and synthesis reserves by character, including prefetch. Caps apply to this app's reservations. Recheck rates before paid operation and keep the provider project exclusive. A quota or session limit ends the call with a friendly message. Other failures offer reconnect. Reconnecting always starts unverified.
