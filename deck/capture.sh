#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Use the repository's disposable TLS rehearsal with the deck capture driver.
rehearsal=$(mktemp)
trap 'rm -f "$rehearsal"' EXIT
sed 's|node scripts/demo_check.js|node deck/capture.js phone|' scripts/demo_check.sh > "$rehearsal"
bash "$rehearsal"
rm -f "$rehearsal"
db=$(docker run --rm -d -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1::5432 pgvector/pgvector:pg16)
trap 'if [[ -n ${server:-} ]]; then kill "$server" || true; fi; docker stop "$db" >/dev/null' EXIT
export DATABASE_URL="postgresql://postgres@$(docker port "$db" 5432/tcp)/postgres"
until docker exec "$db" pg_isready -h 127.0.0.1 -U postgres >/dev/null; do sleep 1; done
.venv/bin/python -m scripts.queue_demo >/dev/null
.venv/bin/python -m uvicorn app.console:app --port 8056 --host 127.0.0.1 &
server=$!
curl -fsS --retry 8 --retry-connrefused http://127.0.0.1:8056/ >/dev/null
node deck/capture.js console
