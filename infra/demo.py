"""SSO-only laptop operations for the single approved stack."""

import argparse
import ipaddress
import json
import re
import socket
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from textwrap import dedent

from common import EIP, IP, PARAMS, SITE, STACK, TAGS, aws, budget, identity

APP = "bharatvoice-app-1"
BRIDGE = (
    "docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "
    + APP
)
HEALTH = "docker inspect -f '{{.State.Health.Status}}' " + APP
USAGE = """docker exec bharatvoice-app-1 python -c 'import sqlite3,json; print(json.dumps(sqlite3.connect("file:/state/demo.sqlite3?mode=ro",uri=True).execute("SELECT day,stage,count(*),sum(cost) FROM charges GROUP BY day,stage").fetchall()))'"""


def host():
    (stack,) = aws("cloudformation", "describe-stacks", "--stack-name", STACK)["Stacks"]
    expected = dict(pair.split(",Value=") for pair in (tag[4:] for tag in TAGS))
    if not expected.items() <= {t["Key"]: t["Value"] for t in stack["Tags"]}.items():
        raise SystemExit("Unexpected stack tags")
    return next(
        o["OutputValue"] for o in stack["Outputs"] if o["OutputKey"] == "Instance"
    )


def state(instance):
    result = aws("ec2", "describe-instances", "--instance-ids", instance)
    return result["Reservations"][0]["Instances"][0]["State"]["Name"]


def remote(instance, command, timeout=90):
    # Restricted to commands with non-sensitive input and output. SSM retains both.
    result = aws(
        "ssm",
        "send-command",
        "--instance-ids",
        instance,
        "--document-name",
        "AWS-RunShellScript",
        "--parameters",
        json.dumps({"commands": [command]}),
    )
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        time.sleep(2)
        rows = aws(
            "ssm",
            "list-command-invocations",
            "--command-id",
            result["Command"]["CommandId"],
            "--details",
        )["CommandInvocations"]
        if not rows or rows[0]["Status"] in {"Pending", "InProgress", "Delayed"}:
            continue
        if rows[0]["Status"] != "Success":
            raise SystemExit("SSM command " + rows[0]["Status"])
        return rows[0]["CommandPlugins"][0]["Output"].strip()
    raise SystemExit("SSM command timed out")


def online(instance):
    data = aws(
        "ssm",
        "describe-instance-information",
        "--filters",
        "Key=InstanceIds,Values=" + instance,
    )
    return any(row["PingStatus"] == "Online" for row in data["InstanceInformationList"])


def validate_window(daily, total, index, expires_at=None):
    if not 0 <= daily <= total <= 100_000:
        raise ValueError("Require 0 <= daily cents <= total cents <= 100000")
    if index and not daily:
        raise ValueError("Indexing requires approved positive caps")

    if expires_at is None:
        return ""
    if not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|\+00:00)",
        expires_at,
    ):
        raise ValueError(
            "--expires-at requires ISO-8601 UTC, e.g. 2027-01-31T18:29:59Z"
        )
    try:
        expiry = datetime.fromisoformat(expires_at)
    except ValueError as exc:
        raise ValueError("--expires-at must be a valid UTC date and time") from exc
    now = datetime.now(UTC)
    if not now < expiry <= now + timedelta(days=60):
        raise ValueError("--expires-at must be in the future and at most 60 days ahead")
    return expiry.isoformat().replace("+00:00", "Z")


def deployment(revision, daily=0, total=0, index=False, expires_at=None):
    """Install the same launcher on retained hosts where cloud-init will not rerun."""
    expiry = validate_window(daily, total, index, expires_at)
    window = f"{daily} {total} {'yes' if index else 'no'}"
    if expiry:
        window += f" {expiry}"
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise ValueError("Expected full commit SHA")
    template = Path(__file__).with_name("stack.yaml").read_text()
    boot = dedent(template.split("<<'BOOT'\n", 1)[1].split("\n          BOOT\n", 1)[0])
    boot = boot.replace("${Revision}", revision)
    return f"""set -eu
umask 077
systemctl stop bharatvoice
systemctl start docker
for container in bharatvoice-caddy-1 bharatvoice-app-1 bharatvoice-db-1; do
  if docker inspect -f '{{{{.Id}}}}' "$container" >/dev/null 2>&1; then
    docker stop "$container" >/dev/null
  fi
done
cat >/usr/local/sbin/bv-boot.new <<'BOOT'
{boot}
BOOT
chmod 700 /usr/local/sbin/bv-boot.new
mv /usr/local/sbin/bv-boot.new /usr/local/sbin/bv-boot
echo '{window}' >/run/bv-window
trap 'rm -f /run/bv-window' EXIT
systemctl start bharatvoice
test "$(cat /opt/bharatvoice/REVISION)" = {revision}
test "$(docker inspect -f '{{{{.Image}}}}' {APP})" = "$(docker image inspect -f '{{{{.Id}}}}' bharatvoice-app)"
docker exec {APP} python -c 'import os; assert (os.environ["SPEECH"],os.environ["DAILY_CENTS"],os.environ["TOTAL_CENTS"]) == ("gnani","{daily}","{total}"); assert all(os.environ[k].strip() for k in ("GNANI_API_KEY","OPENAI_API_KEY_DEMO","META_MODEL_API_KEY"))'
{HEALTH}
"""


def up(instance, current, daily=0, total=0, index=False, expires_at=None):
    validate_window(daily, total, index, expires_at)
    if budget() >= 80:
        raise SystemExit("Budget freeze")
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent, text=True
    ).strip()
    if subprocess.run(
        ["git", "diff", "--quiet", "HEAD", "--", "stack.yaml"],
        cwd=Path(__file__).parent,
        check=False,
    ).returncode:
        raise SystemExit("Use the committed launcher")
    command = deployment(revision, daily, total, index, expires_at)
    if current == "stopped":
        aws("ec2", "start-instances", "--instance-ids", instance)
    elif current not in {"pending", "running"}:
        raise SystemExit("Wait for instance to stop")
    aws("ec2", "wait", "instance-running", "--instance-ids", instance)
    for _ in range(60):
        if online(instance):
            break
        time.sleep(5)
    else:
        raise SystemExit("SSM not online")
    print("SSM online", instance, flush=True)
    if remote(instance, command, 1260) != "healthy":
        raise SystemExit("App unhealthy")
    print("App healthy", revision, flush=True)
    try:
        local_dns = set(socket.gethostbyname_ex(SITE + ".")[2]) == {IP}
    except socket.gaierror:
        local_dns = False
    if not local_dns:
        print(
            "Local DNS pending or mismatched. Checking the approved EIP with full TLS verification."
        )
    for _ in range(36):
        response = subprocess.run(
            [
                "curl",
                "--noproxy",
                "*",
                "--max-time",
                "5",
                "-fs",
                "--resolve",
                f"{SITE}:443:{IP}",
                "https://" + SITE + "/healthz",
            ],
            capture_output=True,
            check=False,
        )
        if response.returncode == 0:
            data = json.loads(response.stdout)
            if data.get("status") == "ok" and data.get("bank") == "SIMULATED":
                print("Public HTTPS healthy at", IP)
                return
        time.sleep(5)
    raise SystemExit("Public TLS or health pending. Check Caddy.")


def teardown(instance, execute):
    (address,) = aws("ec2", "describe-addresses", "--allocation-ids", EIP)["Addresses"]
    if address["PublicIp"] != IP or address.get("InstanceId") != instance:
        raise SystemExit("Unexpected association")
    names = ["/bharatvoice/" + p for p in PARAMS]
    print(
        "EXECUTE" if execute else "DRY RUN",
        "delete stack",
        STACK,
        instance,
        "then delete",
        *names,
        "then release",
        EIP,
    )
    if execute:
        if state(instance) != "stopped":
            raise SystemExit("Stop the instance first")
        aws("cloudformation", "delete-stack", "--stack-name", STACK)
        aws("cloudformation", "wait", "stack-delete-complete", "--stack-name", STACK)
        deleted = aws("ssm", "delete-parameters", "--names", *names)
        if set(deleted["DeletedParameters"]) != set(names):
            raise SystemExit("Check remaining parameters")
        aws("ec2", "release-address", "--allocation-id", EIP)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["up", "down", "status", "console", "teardown"]
    )
    parser.add_argument(
        "--execute", action="store_true", help="Irreversible teardown only"
    )
    parser.add_argument("--daily-cents", type=int, default=0)
    parser.add_argument("--total-cents", type=int, default=0)
    parser.add_argument(
        "--index-kb", action="store_true", help="Allow paid KB build on up"
    )
    parser.add_argument(
        "--expires-at", help="UTC invitation expiry within 60 days (ISO-8601)"
    )
    args = parser.parse_args()
    window = args.daily_cents, args.total_cents, args.index_kb, args.expires_at
    if args.action != "up" and any(window):
        parser.error("Window flags only apply to up")
    try:
        validate_window(*window)
    except ValueError as exc:
        parser.error(str(exc))
    identity()
    instance = host()
    current = state(instance)
    print(instance, current, flush=True)
    if args.action == "teardown":
        teardown(instance, args.execute)
    elif args.execute:
        parser.error("--execute only applies to teardown")
    elif args.action == "up":
        up(instance, current, *window)
    elif args.action == "down":
        if current not in {"stopped", "stopping"}:
            aws("ec2", "stop-instances", "--instance-ids", instance)
        aws("ec2", "wait", "instance-stopped", "--instance-ids", instance)
        print(instance, state(instance))
    elif args.action == "status":
        budget()
        if current == "running" and online(instance):
            print(
                "app status and [UTC day,stage,count,nanodollars]",
                remote(instance, HEALTH + " && " + USAGE),
            )
    elif args.action == "console":
        address = ipaddress.IPv4Address(remote(instance, BRIDGE))
        if not address.is_private or address.is_loopback:
            raise SystemExit("Unexpected bridge")
        aws(
            "ssm",
            "start-session",
            "--target",
            instance,
            "--document-name",
            "AWS-StartPortForwardingSessionToRemoteHost",
            "--parameters",
            json.dumps(
                {
                    "host": [str(address)],
                    "portNumber": ["8011"],
                    "localPortNumber": ["8011"],
                }
            ),
            interactive=True,
        )


if __name__ == "__main__":
    main()
