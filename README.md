# AU Voice Assist | Multilingual inbound banking

**AUreka UC3 · Team GitBooster · Yash Kumar Vaibhav · IIIT Delhi**

[Architecture](docs/ARCHITECTURE.md) · [Evaluation](docs/EVALUATION.md) · [Sample audit trail](docs/reports/d6-audit-trail.md) · [Runbook](docs/DEPLOY.md) · [Requirement coverage](docs/TRACEABILITY.md)

## In 30 seconds

Call from a browser in English, Hindi or Hinglish. The [regional pilot](docs/reports/10a-languages.md) adds Bengali, Gujarati, Kannada, Malayalam, Marathi, Punjabi, Tamil and Telugu. Speak your language on the first turn or request a switch. Regional phrasing is machine-drafted and awaits native-speaker review. Ask about a deposit, interrupt to change the question, then check a balance or block a debit card. Public answers cite the organiser’s knowledge base. Personal requests go through keypad verification. Card changes require a separate confirmation. If a person is needed, the assistant sends a short summary to a named team and checks for a receipt.

**Banking, identity verification and team queues are SIMULATED.** Use synthetic scenarios only. Never speak credentials or enter real banking details.

## Quick start

For a free local browser call on Linux, install Docker Compose v2.20.2+, uv, Python 3.12, Node 22 or 24, Chrome, curl and OpenSSL. Free ports 80 and 443. From the repository root run

```sh
uv sync --locked
npm ci --ignore-scripts --no-audit --no-fund
npm test
CAPTURE=1 scripts/demo_check.sh
```

The script starts a disposable HTTPS stack, drives a synthetic microphone through verification and card confirmation, then removes the stack. Fake speech returns a fixed request. No API keys are needed. For manual use see [interactive local setup](docs/DEPLOY.md#free-rehearsal) and open `https://bharatvoice.localhost/softphone`. Free mode cannot answer arbitrary speech.

For lint and Python tests, point `DATABASE_URL` at a disposable PostgreSQL 16 database with pgvector installed and schema creation allowed. Install eSpeak NG and PostgreSQL client tools. Database tests can skip without the URL.

```sh
export DATABASE_URL="${DATABASE_URL:?set a disposable test database URL}"
make test
uv run --frozen python -m scripts.integration
```

The [CI workflow](.github/workflows/ci.yml) lists the full checks. Live speech and KB indexing incur charges and require [operator setup](docs/DEPLOY.md).

## Demo journeys

| Try in a live demo | Watch for |
|---|---|
| Compare savings and fixed deposits in English | Public evidence, terms and qualifications without verification |
| Ask for a savings balance in Hindi, then select an account in English | Silent keypad verification and masked choices |
| Report a lost debit card in Hinglish | Clarification, readback and separate confirmation before a block |
| Dispute a payment or request a team | Context and a SIMULATED queue receipt |

The [six acceptance scripts](docs/SPEC.md#demo-scripts) also cover refusal and timeout recovery. The [D6 JSON](docs/reports/d6-audit-trail.json) shows one call across three journeys.

## Repository map

- `web/`, `app/`, `voice/` contain the browser, FastAPI call service and speech adapters.
- `dialogue/`, `kb/`, `data/kb/` handle conversation, evidence and tariff lookup.
- `control/`, `bank/`, `db/` enforce [policy](docs/CONTROL-LAYER.md) and store SIMULATED state.
- `tests/`, `scripts/`, `bench/` contain checks, replay tools and measured runs. `infra/` contains AWS deployment tooling.

## Disclosures

- **Data** comes from the [organiser package](data/organiser/README.md), including synthetic banking records, CASA and term deposits, assets, investments and insurance, the 23 April 2026 rates sheet, test cases and three recordings. Additional fixtures and speech samples are synthetic.
- **Live services** include Gnani Prisma and Timbre, OpenAI gpt-live-transcribe and gpt-4o-mini-tts speech fallback, OpenAI GPT-6 Luna with Meta Muse Ember 1.1 fallback for structured proposals, and OpenAI text-embedding-3-small for indexing. Protected reads use local eSpeak NG. Audio can reach speech providers before filtering. Older experiments used other providers and models.
- **Hosting** uses AWS Mumbai, Caddy, Docker, PostgreSQL and pgvector. The hosted phone requires a private invitation during an active window. No real bank or human contact centre is connected.

## Known limitations

The projected cost exceeds ₹2 per connected minute. Hindi speech tests used synthetic clips. Multi-part questions, changing subjects and implied amounts can produce incomplete or incorrect replies. The browser disclosure still names only OpenAI. Review [provider exposure](docs/ARCHITECTURE.md) and [measurement limits](docs/EVALUATION.md) before a live demonstration.
