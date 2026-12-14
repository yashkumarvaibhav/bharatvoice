# BharatVoice (AU Voice Assist)

Private AUreka UC3 prototype. All banking and integrations are SIMULATED. Step 01 exposes only a health check.

## Local Docker Compose

Run from the repository root with Docker Compose v2 or later.

```sh
docker compose up --build -d
docker compose logs app
curl --retry 12 --retry-connrefused --retry-delay 2 http://127.0.0.1:8000/healthz
docker compose exec db psql -U postgres -c 'SELECT count(*) FROM bank_transaction'
docker compose down
```

Expect `{"status":"ok","bank":"SIMULATED"}` and 1742 rows. PostgreSQL 16 uses a private shared Unix socket with local trust and no TCP listener. Keep the image, volumes and source private. This is a local development setup only. Startup validates and imports the fixed workbook before serving. Restarts preserve controls and existing rows. Use a fresh Compose project for a different dataset.

## Python development

Install uv. It selects Python 3.12. For full tests and local serving, export DATABASE_URL pointing at an isolated PostgreSQL 16 database with table creation rights. No .env file is automatically loaded.

```sh
uv sync --locked
export DATABASE_URL=postgresql:///bharatvoice
make seed
make test
make run
```

Without DATABASE_URL the PostgreSQL test skips locally. CI supplies a fresh service. The test uses temporary tables and rolls back. Rebuild passages with `uv run python -m kb.extract`. Try `uv run python -c "from kb.search import search; print(search('one year FD rate',1))"`. English keyword hits are evidence candidates only. Verify the complete conditions and date before quoting.

See [requirements](docs/SPEC.md), [coverage](docs/TRACEABILITY.md), [cases and gaps](docs/TEST-CASES.md) and [progress](docs/reports/01-repo-bootstrap.md).
