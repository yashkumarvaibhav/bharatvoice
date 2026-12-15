"""One private, operator-controlled J6 window. Never add a fault flag to the socket."""

import argparse
import asyncio
import json

from common import identity
from demo import host, remote
from rehearse import OUT, run, summary

# A separate command for the same app container, image and state. No new
# service or listener. Only the SIMULATED Control constructor changes.
ENTRY = """import os,functools,runpy
os.environ["BV_HOSTED"]="1"
from app import live
live.Control=functools.partial(live.Control,fault="timeout_before")
runpy.run_module("app.serve",run_name="__main__")"""
OVERRIDE = json.dumps({"services": {"app": {"command": ["python", "-c", ENTRY]}}})
START = f"""set -eu
umask 077
trap 'rm -f /run/bv-j6.json' EXIT
cat >/run/bv-j6.json <<'END'
{OVERRIDE}
END
sed 's@COMPOSE_FILE=compose.production.yaml@COMPOSE_FILE=compose.production.yaml:/run/bv-j6.json@' /usr/local/sbin/bv-boot | bash >/dev/null 2>&1
echo ready"""
RESTORE = """set -eu
/usr/local/sbin/bv-boot >/dev/null 2>&1
docker inspect --format '{{json .Config.Cmd}}' bharatvoice-app-1"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--paid", type=int, required=True)
    args = parser.parse_args()
    identity()
    instance = host()
    target = OUT / f"run-{args.paid}.json"
    if target.exists():
        raise SystemExit("Choose a fresh run id")
    OUT.mkdir(exist_ok=True)
    try:
        if remote(instance, START, 300) != "ready":
            raise SystemExit("Timeout fixture unavailable")
        asyncio.run(run(instance, ["J6"], target, True))
    finally:
        command = json.loads(remote(instance, RESTORE, 300))
        if command[:2] != ["sh", "-c"] or "exec python -m app.serve" not in command[2]:
            raise SystemExit("Check deployed entrypoint")
        print("Restored production entrypoint")
    summary()


if __name__ == "__main__":
    main()
