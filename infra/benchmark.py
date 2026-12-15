"""Single approved main-only window. Run via repo demo up/down with a shutdown trap."""

import asyncio
import json
import time

import rehearse
from common import identity
from demo import USAGE, host, remote

from dialogue import budget
from scripts.benchmark import HOST_BASE, HOST_BOUND, OUT, configure, save, settle_host
from scripts.benchmark.socket import Timed

MAIN = "3654e1ebe89824ec099054b73aae3f87b14362df"
# The launcher, Dockerfile, compose config and runtime inputs are unchanged
# relative to f4aca1f. Fail closed on a different base or a runtime change.
DEPLOY = f"""set -eu
cd /opt/bharatvoice
test "$(git rev-parse HEAD)" = f4aca1f9cc7775c843ed27fc8c40b09fa6d5c8ea || test "$(git rev-parse HEAD)" = {MAIN}
git -c core.filemode=false diff --quiet HEAD --
git fetch -q --no-tags --filter=blob:none https://github.com/yashkumarvaibhav/bharatvoice.git refs/heads/main
test "$(git rev-parse FETCH_HEAD)" = {MAIN}
git diff --quiet HEAD FETCH_HEAD -- app bank control db dialogue kb voice web data Dockerfile .dockerignore Caddyfile compose.production.yaml pyproject.toml uv.lock
git -c core.filemode=false checkout -q --detach FETCH_HEAD
git rev-parse HEAD >REVISION
systemctl restart bharatvoice
cat REVISION
"""
QUERY = """docker exec -i bharatvoice-app-1 python - <<'PY'
import json, os, psycopg
from app.console import timeline
with psycopg.connect(os.environ["DATABASE_URL"]) as db:
    high = db.execute("SELECT coalesce(max(event_id),0) FROM audit_event").fetchone()[0]
    # Keep the SSM command summary small. Only J4 transfers with consent.
    rows=db.execute("SELECT call_id FROM audit_event WHERE event_id>%s AND event='queue_acknowledged' AND detail='Card Disputes' ORDER BY event_id LIMIT 1", (LOW,)).fetchall()
    print(json.dumps([high,[timeline(db,c) for (c,) in rows]]))
PY"""


def events(instance, low):
    return json.loads(remote(instance, QUERY.replace("LOW", str(int(low)))))


def total(receipt):
    return sum(r[3] for r in receipt)


async def measure(instance, data):
    names = ["J4", "J2", "J3", "J1", "J5"]
    digits = rehearse.keypad(instance)
    audio = await rehearse.callers(instance, names)
    for name in names:
        row = {"journey": name, "steps": [], "turns": [], "passed": False}
        data["calls"].append(row)
        start = time.monotonic()
        try:
            async with asyncio.timeout(120), rehearse.socket() as ws:
                connected = time.monotonic()
                timed = Timed(ws, row)
                timed.since = start
                timed.metric = "greeting_ms"
                try:
                    await rehearse.journey(timed, name, digits, row, audio)
                    row["passed"] = True
                finally:
                    row["connected_ms"] = round(1000 * (time.monotonic() - connected))
        except Exception as exc:  # noqa: BLE001 - keep only type, never payload
            row["error"] = type(exc).__name__
        print(name, row["steps"], row["passed"], flush=True)
        save("internet.json", data)
        await asyncio.sleep(5)


def main():
    configure()
    identity()
    if (OUT / "internet.json").exists() or not any(
        r[1] == "internet" and r[3] == HOST_BOUND for r in budget.totals()
    ):
        raise SystemExit("Need an unused internet reservation")
    instance = host()
    if remote(instance, DEPLOY, 300) != MAIN:
        raise SystemExit("Unexpected revision")
    before = json.loads(remote(instance, USAGE))
    if not HOST_BASE <= total(before) < 500_000_000:
        raise SystemExit("Unexpected usage")
    high, _ = events(instance, 2**63 - 1)
    data = {"bank": "SIMULATED", "revision": MAIN, "before": before, "calls": []}
    try:
        asyncio.run(measure(instance, data))
    finally:
        save("internet.json", data)
        data["after"] = json.loads(remote(instance, USAGE))
        save("internet.json", data)
        settle_host(total(before), total(data["after"]))
        _, traces = events(instance, high)
        for trace in traces:
            if (
                trace
                and trace[-1]["event"] == "call_ended"
                and any(e["event"] == "queue_acknowledged" for e in trace)
            ):
                save(
                    "d6.json",
                    {
                        "bank": "SIMULATED",
                        "call": "J4",
                        "revision": MAIN,
                        "events": trace,
                    },
                )
                break
        else:
            raise RuntimeError("No complete J4 trace")


if __name__ == "__main__":
    main()
