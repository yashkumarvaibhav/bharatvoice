#!/usr/bin/env bash
# Disposable local HTTPS rehearsal. No real secrets, cloud providers or external CA.
set -euo pipefail
export COMPOSE_FILE=compose.production.yaml COMPOSE_PROJECT_NAME=bv06a-$(openssl rand -hex 6)
export SITE=bharatvoice.localhost ISSUER=internal BIND_IP=127.0.0.1
export DEMO_ORIGINS=https://$SITE DEMO_TURNS=3 DEMO_SECONDS=90 DEMO_CONCURRENCY=2
export SPEECH=fake DAILY_CENTS=0 TOTAL_CENTS=0 OPENAI_API_KEY_DEMO= GNANI_API_KEY= META_MODEL_API_KEY=
export DEMO_EXPIRES_AT=$(date -u -d '+1 hour' +%FT%TZ)
export DEMO_ACCESS_CODE=$(openssl rand -hex 20) HMAC_KEY=$(openssl rand -hex 32) KEYPAD_KEY=$(openssl rand -hex 32)
export BV_ADMIN_KEY=$(openssl rand -hex 32)
tmp=$(mktemp -d)
cleanup() {
  docker compose down --volumes --rmi local
  rm -rf "$tmp"
}
trap cleanup EXIT
docker compose up --build -d --wait --wait-timeout 120
test "$(docker compose exec -T app id -u)" = 10001
for service in app db; do
  test "$(docker inspect -f '{{len .HostConfig.PortBindings}}' "$(docker compose ps -q "$service")")" = 0
done
docker compose exec -T app python - <<'PY'
import asyncio
from urllib.request import urlopen
from voice.private import piper, pronunciation

# Exercise the installed models as the read-only, non-root app. No fallback.
async def voices():
    for language, text in (("en", "Your balance is ₹500."), ("hi", "आपके खाते में ₹500 हैं।")):
        pcm = b"".join([part async for part in piper(pronunciation(text, language), language)])
        assert len(pcm) > 16000 and len(pcm) % 2 == 0 and any(pcm)

asyncio.run(voices())
from dialogue.answers import answer
from kb.rate_table import publication
assert publication()["rows"]
assert answer("compare savings and FD", "en").citations
assert b"Agent console" in urlopen("http://localhost:8011/").read()
assert b"SIMULATED" in urlopen("http://localhost:8011/queue").read()
PY
test "$(curl -sS --retry 10 --retry-connrefused -o /dev/null -w '%{redirect_url}' "http://$SITE/")" = "$DEMO_ORIGINS/"
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt "$tmp/ca.crt"
curl --cacert "$tmp/ca.crt" -fsS "$DEMO_ORIGINS/healthz" | grep -q SIMULATED
test "$(curl --cacert "$tmp/ca.crt" -sS -o /dev/null -w '%{redirect_url}' "$DEMO_ORIGINS/admin")" = "$DEMO_ORIGINS/admin/"
for path in admin/ admin/admin.css admin/admin.js admin/customers admin/records/12; do
  test "$(curl --cacert "$tmp/ca.crt" -sS -o /dev/null -w '%{http_code}' "$DEMO_ORIGINS/$path")" = 401
  printf 'user = "admin:%s"\n' "$BV_ADMIN_KEY" | curl --config - --cacert "$tmp/ca.crt" -fsS -o /dev/null "$DEMO_ORIGINS/$path"
done
for path in admin.js admin.css customers records/1 web/admin.html web/admin.js console console.html console.js web/console.html web/console.js queue internal/calls/demo/keypad docs openapi.json; do
  test "$(curl --cacert "$tmp/ca.crt" -sS -o /dev/null -w '%{http_code}' "$DEMO_ORIGINS/$path")" = 404
done
uv run --frozen python - "$tmp/ca.crt" <<'PY'
import asyncio,os,ssl,sys
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

async def check():
    ctx = ssl.create_default_context(cafile=sys.argv[1])
    for origin in (None, "http://"+os.environ["SITE"], os.environ["DEMO_ORIGINS"]+".example"):
        try:
            async with connect("wss://"+os.environ["SITE"]+"/call",origin=origin,
                               ssl=ctx,host="127.0.0.1",proxy=None):
                raise AssertionError("Unexpected admission")
        except InvalidStatus as exc:
            assert exc.response.status_code == 403
asyncio.run(check())
PY
DEMO_PIN=$(openssl s_client -connect 127.0.0.1:443 -servername "$SITE" </dev/null 2>/dev/null |
  openssl x509 -pubkey -noout | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | openssl base64)
export DEMO_PIN
docker compose exec -T -w /state app python - < scripts/callers.py | node scripts/demo_check.js
docker compose logs > "$tmp/logs"
docker compose exec -T app cat /state/.demo-codes.json | uv run --frozen python -c '
import json,os,sys
logs = open(sys.argv[1]).read()
assert all(os.environ[name] not in logs for name in ["DEMO_ACCESS_CODE","HMAC_KEY","KEYPAD_KEY","BV_ADMIN_KEY"])
assert all(row["code"] not in logs for row in json.load(sys.stdin))
from openpyxl import load_workbook
assert all(str(row[1]) not in logs for row in list(load_workbook("data/organiser/Inbound_Voice_Agent_Dummy_Data.xlsx",read_only=True)["Customer_Master"].values)[1:])
assert "Permanently block my debit card" not in logs
' "$tmp/logs"
