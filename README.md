# BharatVoice (AU Voice Assist)

Private AUreka UC3 prototype. All banking and integrations are SIMULATED. Step 03 adds an internal policy API. The mock bank has no HTTP routes.

## 04b dialogue · SIMULATED banking

[Results, caveats and provider status](docs/reports/04b-dialogue-llm.md) · [browser states](docs/reports/04b-sheet.jpg)

Use Python 3.12 and PostgreSQL 16 with server binaries under `pg_config --bindir`.
Run as an ordinary local user. The following checks use a disposable Unix-socket
database. The socket check also needs the system eSpeak NG library.

```sh
uv sync --locked
.venv/bin/python -m scripts.compare_dialogue compare rules fake
.venv/bin/python -m scripts.change_smoke
.venv/bin/python -c 'from scripts.eval_v2.data import load; print(len(load()[0]))'
```

The first command after setup compares deterministic fallback with forced provider
timeouts on reference text, the saved transcripts and the 24 scripts. It refreshes
the development rules rows. The second runs a synthetic caller through the real
loopback WebSocket with fake providers, muted verification and a fresh confirmation.
The last command checks the pinned manifest, including the holdout, without inference.
Run `.venv/bin/python -m scripts.summary_04b` to refresh the report from the
committed rows. The OpenAI arm improved saved transcript scores but lost blind KB
coverage and missed the live latency goal. Keep rules as the default for demonstrations. The historical
`python -m scripts.eval_v2` command rewrites 04a files, so use the 04a revision
in a separate checkout for historical reproduction.

For the live change-of-mind demo, say “Temporarily block my debit card”, verify on
the keypad, press Cancel, then say “Only disable online payments, keep ATM active”.
Check the new ending and consequence before pressing Confirm. “What did you do?”
repeats the authenticated result. Use a fresh seed with ECOM enabled. All changes
are SIMULATED and persist in the selected database.

## Live softphone · SIMULATED banking

For laptop development use Python 3.12, uv, Chrome, PostgreSQL 16, FFmpeg and
`libespeak-ng.so.1`. Use a private empty local database. Seed once, then reuse the
same database and the private verifier file. The queue console uses the same DATABASE_URL.

```sh
createdb bv_live
export DATABASE_URL=postgresql:///bv_live
uv sync --locked --extra speech
.venv/bin/python -m bank.seed
# Only for authorised paid calls using the private demo project.
DIALOGUE=openai SPEECH=openai .venv/bin/uvicorn app.live:app --host 127.0.0.1 --port 8010 --no-access-log
```

The OpenAI provider loads only `OPENAI_API_KEY_DEMO` from the private
`~/.config/aureka/openai-api-key-demo.env` file at runtime. Keep that file mode 0600.
The server sends speech for transcription and trusted reply text for synthesis.
Use only approved synthetic content. Never paste a key into the browser or terminal.
Use `DIALOGUE=rules` (default), `openai`, or `bedrock`. The last two send a
redacted turn and minimal slots, never the keypad value, proof or bank result text.
Bedrock uses `AWS_PROFILE=aureka` SSO, TeamDeveloper and the Mumbai endpoint with
Nova 2 Lite global routing. The recorded smoke was denied. No additional paid run
is part of the offline setup.

One 04b ledger at `~/.local/state/bharatvoice/04b.sqlite3` caps each provider at
USD 1 across processes including failed attempts, speech and comparison. Inspect
provider, stage, count, reserved nanodollars and reported model tokens offline with
`.venv/bin/python -c 'from dialogue.budget import totals; print(totals())'`.
Do not clear the ledger or distribute the run over multiple hosts. Keep the historical
02b ledgers intact. CI uses fakes. An inference failure falls back to rules.

For the slower offline fallback, use the same setup and run these commands
instead of starting the OpenAI server.

```sh
# One-time download of public weights. CPU calls use local files only.
.venv/bin/python -c 'from faster_whisper import WhisperModel; WhisperModel("small", device="cpu", compute_type="int8")'
SPEECH=local .venv/bin/uvicorn app.live:app --host 127.0.0.1 --port 8010 --no-access-log
```

Open [the softphone](http://127.0.0.1:8010/), select a language, start the call and
grant microphone permission. Use headphones and synthetic example requests only.
Try “What is my savings account balance?” Pause after each turn. Use the first
SIMULATED customer from the private verifier file for keypad entry. Never speak
a code. The keypad masks input and disables the mic. Confirm and Cancel remain
separate buttons. An acknowledged transfer ends recognition. Hang up before
starting another call. Run `DATABASE_URL=postgresql:///bv_live .venv/bin/uvicorn app.console:app --host 127.0.0.1 --port 8011 --no-access-log`
in another terminal for [the console](http://127.0.0.1:8011/).

The development server is for trusted loopback use. Never expose or forward it.
The default is the laptop fallback. The optional borrowed GPU is strictly for
development with approved synthetic input, never demo or owner recordings.
See [development setup and evidence](docs/reports/02b-live-speech.md).
No remote queue, persistent microphone audio or transcript history.

For an authorised Mumbai cloud run, the SSO setup and entry point are below.
**Both authorised 02b attempts have been consumed.** The ledger blocks another.
The historical Polly reservation exceeds the owner's revised cap, so replies use
local stock speech. Leave the ledger intact. Do not run cloud commands for CI or
offline development.

```sh
export AWS_PROFILE=aureka
aws sso login --profile aureka
aws sts get-caller-identity --region ap-south-1
# Check AWSReservedSSO_TeamDeveloper before starting a separately authorised run.
SPEECH=aws .venv/bin/uvicorn app.live:app --host 127.0.0.1 --port 8010 --no-access-log
```

Replay committed scores offline with `uv run --frozen python -m scripts.bench_speech score`.
The live browser check uses synthetic media, fake speech providers and a disposable
schema. Follow the next section's prerequisites and run `uv run --frozen python -m scripts.live_check`.

## Local integrated replay · SIMULATED

From the repository root use uv, Node 22 or 24, installed Chrome and a local PostgreSQL 16
database where you can create schemas. The example uses a local Unix socket. Substitute an
existing local database as needed. No API keys, manual codes or separate seed step are needed.

```sh
export DATABASE_URL=postgresql:///postgres
uv sync --frozen
npm ci --ignore-scripts --no-audit --no-fund
npm test
make test
uv run --frozen python -m scripts.integration
```

The last command opens headless Chrome and runs J1–J6 plus adverse cases. Add
`--headed` to watch the automated clicks with the [offline greeting prerequisites](#browser-softphone--simulated).
The harness supplies synthetic mic tracks, selects a language and sends fixed synthetic turns to
the real dialogue session. **Live STT is unavailable.** Responses after the greeting are text.
Use no real customer input. The softphone runs offline and the agent console listens only on
127.0.0.1 at a temporary port. The harness checks the same BV reference and timeline on
acknowledged transfers. It drops its fresh schema on normal exit or a handled test failure.

See the [05a report](docs/reports/05a-local-integration.md), [redacted export](docs/reports/05a-traces.json)
and [captures](docs/reports/05a-sheet.jpg). For an intentional refresh, run
`uv run --frozen python -m scripts.integration --capture` with the reference fonts installed.
This replaces the JPEGs and JSON. Repeat without flags to compare a new run against the export.
The standalone demos below remain independent.

## Offline dialogue · SIMULATED

Run from the repository root with Python 3.12 and uv. Public text turns need no speech
adapter, model, credentials or database. Use organiser or synthetic inputs only.

```sh
uv sync --frozen
uv run --frozen python - <<'PY'
from dialogue.session import Session
def public_only(request):
    raise RuntimeError("This example only supports public questions")
session = Session(public_only, "en")
for text in ("How is a fixed deposit different from a savings account?",
             "Hindi please", "तीन साल की एफडी पर ब्याज क्या है?"):
    reply = session.turn(text)
    print(reply.bank, reply.language, reply.text)
    for p in reply.citations:
        print(p["source"], p["section"], p["page"], p["effective_date"], p["id"])
PY
uv run --frozen python -m scripts.evaluate_kb
uv run --frozen pytest -q tests/test_dialogue.py tests/test_kb.py
```

Use one serial session per call. Set `language` to `en`, `hi` or `hinglish` and supply a
caller-approved `today` for relative dates. The trusted adapter receives only a typed
`Request`, adds its own call/customer IDs to construct `app.contracts.Proposal` and submits
to [Control](docs/CONTROL-LAYER.md). Return only the proposal decision. Keep verifier
responses, proof, confirmation IDs and keypad events in the adapter. Call `resume()` after
independent verification. Forward cancellations immediately, invalidate outstanding events
and call `outcome(decision)` only for the corresponding keypad result. Discard the session
at hang-up. Never log raw turns. See [adapter tests](tests/test_dialogue.py) for a local
PostgreSQL example. Set DATABASE_URL as below to include integration tests.

[Step 04 results and limits](docs/reports/04-dialogue-kb.md) cover retrieval, grounded
replies, gaps and handoff offers. Live recognition and queue delivery remain separate.

## Browser softphone · SIMULATED

This standalone step needs no keys, database, web server or bank service. Use Linux with
Chrome, Node 22 or 24, Python 3.12 and system eSpeak NG (libespeak-ng.so.1 with English
and Hindi data). Use installed Noto Sans and Noto Sans Devanagari for the reference layout.
From the repository root install the locked browser driver once, then launch offline.

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm run phone
```

Choose English, हिंदी or Hinglish. **Listen without microphone** plays the stock
greeting. **Start call** requests microphone permission for sound detection. Use only
synthetic or organiser audio. Interrupt playback with sound or **Stop greeting**.
Changing language cancels the previous turn. Keypad pauses input and accepts no digits.
End the call to release the microphone. Opening web/softphone.html directly gives
text fallback without the local synthesis bridge.

**Speech recognition is blocked.** Language changes use buttons. Hinglish uses the Hindi
voice with transliterated English. See [step 02](docs/reports/02-voice-spike.md) for
measurements, provider gaps, screenshots and reproduction. Run `npm test` for the browser
suite without eSpeak or microphone hardware. The following setup applies to the separate
SIMULATED backend.

## Local keys

Generate two independent keys before either startup path. Use a private shell with tracing off.
Keep the same keys across restarts to retain valid signatures. Tests provide their own keys.

```sh
export HMAC_KEY="$(openssl rand -hex 32)"
export KEYPAD_KEY="$(openssl rand -hex 32)"
```

## Local Docker Compose

Run from the repository root with Docker Compose v2 or later.

```sh
docker compose up --build -d
docker compose logs app
curl --retry 20 --retry-all-errors --retry-delay 2 http://127.0.0.1:8000/healthz
docker compose exec db psql -U postgres -c 'SELECT count(*) FROM bank_transaction'
# Optional on first seed, to use the five entries locally
(umask 077 && docker compose cp app:/service/.demo-codes.json .demo-codes.json)
docker compose down
```

Expect `{"status":"ok","bank":"SIMULATED"}` and 1742 rows. PostgreSQL 16 uses a private shared Unix socket with local trust and no TCP listener. Keep the image, volumes and source private. This is a local development setup only. Startup validates and imports the fixed workbook before serving. Restarts preserve controls and existing rows. Use a fresh Compose project for a different dataset.

## Python development

Install uv. It selects Python 3.12. For full tests and local serving, export DATABASE_URL pointing at an isolated PostgreSQL 16 database with schema creation rights. No .env file is automatically loaded.

```sh
uv sync --locked
export DATABASE_URL=postgresql:///bharatvoice
make seed
make test
make run
```

Without DATABASE_URL the PostgreSQL tests skip locally. CI supplies a fresh service. Tests use isolated schemas with rollback or cleanup. Rebuild passages with `uv run python -m kb.extract`. Try `uv run python -c "from kb.search import search; print(search('one year FD rate',1))"`. Multilingual search hits are evidence candidates only. Verify the complete conditions and date before quoting.

## SIMULATED verification and internal calls

On a fresh seed the verifier creates a private `.demo-codes.json` in the working directory.
The five entries use opaque `customer_id` UUIDs in workbook order. The first supports J2 and J3.
Keep the file private and out of logs, chat and source control. Use digits only on the trusted keypad.
Reseeding preserves credentials. If the file is lost or the app container is replaced while its database
survives, regenerate with `uv run --frozen python -m bank.seed --rotate-demo` or
`docker compose exec app python -m bank.seed --rotate-demo` and repeat the copy command for Compose.
Rotation keeps the five UUIDs and revokes their sessions. Use the file for the matching database only.

Send JSON by POST to `/internal/calls/{call_id}/` plus one suffix below. Use a fresh UUID per call.
The trusted call adapter supplies the call and customer UUIDs, stores the verification signature and
adds it as `X-Verification`. Only the trusted keypad adapter gets `X-Keypad-Key` from `KEYPAD_KEY`.
Never place secrets in URLs. Keep keys, signatures, keypad data and confirmation handles out of model context.

| Suffix | JSON body fields | Headers | Response |
|---|---|---|---|
| `keypad` | `customer_id`, eight-character demo digit string in `code` | X-Keypad-Key | VERIFIED returns signature and expires_at |
| `proposal` | `customer_id`, `intent`, optional `entities`, `action` for debit_action only | X-Verification after verification | Scoped decision or CONFIRM_REQUIRED |
| `confirmation` | `customer_id`, `request_id`, `action`, `last4` from pending action | Both headers | Only APPLIED permits a success claim |

For example, merge the adapter's customer UUID with `{"intent":"balance","entities":{"slot":1}}`
or `{"intent":"debit_action","action":"temporary_block"}`. A proposal never writes a card change.
Return envelopes contain `bank` set to `SIMULATED`, `code`, `fields` and `gaps`.
See [control rules and sequences](docs/CONTROL-LAYER.md), [step 03 report](docs/reports/03-control-layer.md)
and [policy replay](docs/reports/03-policy-cases.md).

See [requirements](docs/SPEC.md), [coverage](docs/TRACEABILITY.md), [cases and gaps](docs/TEST-CASES.md) and [progress](docs/reports/01-repo-bootstrap.md).

## Agent console and D6 · SIMULATED

Use a fresh private PostgreSQL 16 database for each replay. This offline demo seeds the organiser workbook,
exercises a temporary debit block on a synthetic card and leaves seven journeys for inspection. It needs
Python 3.12, uv and a local PostgreSQL role with database creation rights for these commands.

```sh
uv sync --locked
demo_db=bv_queue_$(date +%s)
createdb "$demo_db"
export DATABASE_URL="postgresql:///$demo_db"
uv run --frozen python -m scripts.queue_demo > /tmp/bv-d6.json
psql "$DATABASE_URL" -c 'SELECT * FROM journey_report ORDER BY language,reason'
uv run --frozen uvicorn app.console:app --host 127.0.0.1 --port 8056 --no-access-log
```

Open [the local console](http://127.0.0.1:8056/). Select a team, accept a waiting request, reload,
then return it to the queue. A separate private browser session represents a second agent. Refresh
for new events. The local session cookie distinguishes simulated agents only. Keep the server on loopback.
This is separate from the internal API, Docker image and standalone softphone.

For screenshots use Chrome, Node 22 or 24 and the reference fonts from the softphone section.
With the server running on fresh demo data, run `npm ci --ignore-scripts --no-audit --no-fund`
then `node scripts/capture_console.js`. This claims and releases the first ticket and replaces
the step 05 screenshots. Run `make test` with DATABASE_URL set to verify the committed
[D6 trace](docs/reports/05-d6.json) against a fresh replay, ignoring only timestamps.

The trusted adapter constructs one `control.queue.Handoff(control, call_id)` per serial session.
Pass each turn, resume and outcome reply through `observe(reply)` and use the returned offer.
On explicit acceptance call `accept()` outside a database transaction. Use its returned wording.
Retry the same offer after a lost reply. After reconnect, `deliver(control, call_id)` retries an
already persisted request and returns its committed receipt. Only a receipt confirms queue delivery.
See [step 05](docs/reports/05-escalation-audit.md) for routing, reporting definitions and limitations.
