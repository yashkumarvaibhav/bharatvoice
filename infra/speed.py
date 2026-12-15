"""One bounded 07b WSS window, existing SIMULATED demo host and volume only."""

import argparse
import asyncio
import json
import re
import subprocess
import time

import rehearse
from common import identity
from demo import USAGE, host, remote

from dialogue import budget
from scripts.benchmark.socket import Timed
from scripts.benchmark.speed import OUT, configure, save, usage

BRANCH = "task/07b-speed-answers"
BASE = "3654e1ebe89824ec099054b73aae3f87b14362df"
CAP = 500_000_000
PREVIOUS = 421_041_522  # sum of the four closing 07 volume rows
HOLD = CAP - PREVIOUS


def reserve():
    with budget.ledger() as db:
        if db.execute("SELECT 1 FROM charges WHERE stage='internet'").fetchone():
            raise SystemExit("Already reserved")
        budget.reserve_demo(db, "openai", "internet", HOLD)
    usage()


def receipt(instance):
    rows = json.loads(remote(instance, USAGE))
    total = sum(r[3] for r in rows)
    if not PREVIOUS <= total <= CAP:
        raise SystemExit("Unexpected host ledger")
    return rows, total


def deployment(revision):
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError("Invalid revision")
    # The existing launcher refreshes environment and starts Compose, but
    # does not rebuild an existing image. Check the running files as well.
    return f"""set -eu
cd /opt/bharatvoice
umask 022
test "$(git rev-parse HEAD)" = {BASE} || test "$(git rev-parse HEAD)" = {revision}
git -c core.filemode=false diff --quiet HEAD --
repo=https://github.com/yashkumarvaibhav/bharatvoice.git
git fetch -q --no-tags --filter=blob:none "$repo" refs/heads/{BRANCH}
test "$(git rev-parse FETCH_HEAD)" = {revision}
git -c url.https://github.com/.insteadOf=git@github.com: -c core.filemode=false checkout -q --detach FETCH_HEAD
git rev-parse HEAD >REVISION
image=$(docker inspect -f '{{{{.Config.Image}}}}' bharatvoice-app-1)
docker build -q -t "$image" . >/dev/null 2>&1
systemctl restart bharatvoice
test "$(docker inspect -f '{{{{.Image}}}}' bharatvoice-app-1)" = "$(docker image inspect -f '{{{{.Id}}}}' "$image")"
for file in app/live.py voice/openai_speech.py dialogue/session.py kb/phrasing.py; do
  test "$(sha256sum "$file" | cut -d' ' -f1)" = "$(docker exec bharatvoice-app-1 sha256sum "/service/$file" | cut -d' ' -f1)"
done
cat REVISION
"""


async def measure(instance, data):
    digits = rehearse.keypad(instance)
    for name in ("J4", "J2", "J5"):
        # Reserve enough headroom for a continuation and warmup per call.
        if CAP - receipt(instance)[1] < (38 if name == "J2" else 27) * 1_000_000:
            data.setdefault("skipped_for_budget", []).append(name)
            continue
        audio = await rehearse.callers(instance, [name])
        row = {"journey": name, "turns": [], "steps": [], "passed": False}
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
        except Exception as exc:  # noqa: BLE001 - no payloads
            row["error"] = type(exc).__name__
        print(name, row["steps"], row["passed"], flush=True)
        save("internet.json", data)
        await asyncio.sleep(5)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["reserve", "measure"])
    args = parser.parse_args()
    configure()
    if args.action == "reserve":
        return reserve()
    if (OUT / "internet.json").exists() or not any(
        r[1] == "internet" and r[3] == HOLD for r in budget.totals()
    ):
        raise SystemExit("Need an unused reservation")
    identity()
    instance = host()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    before, _ = receipt(instance)
    if remote(instance, deployment(revision), 480) != revision:
        raise SystemExit("Failed deployment check")
    data = {"bank": "SIMULATED", "revision": revision, "before": before, "calls": []}
    try:
        asyncio.run(measure(instance, data))
    finally:
        save("internet.json", data)
        data["after"], total = receipt(instance)
        save("internet.json", data)
        with budget.ledger() as db:
            if (
                db.execute(
                    "UPDATE charges SET cost=? WHERE stage='internet' AND cost=?",
                    (total - PREVIOUS, HOLD),
                ).rowcount
                != 1
            ):
                raise RuntimeError("Missing reservation")
        usage()


if __name__ == "__main__":
    main()
