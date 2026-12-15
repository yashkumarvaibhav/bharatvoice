"""SSO-only laptop operations for the single approved stack."""

import argparse
import ipaddress
import json
import socket
import subprocess
import time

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


def up(instance, current):
    if budget() >= 80:
        raise SystemExit("Budget freeze")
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
    check = f"""for i in $(seq 1 150); do
      if systemctl is-active --quiet bharatvoice && [ "$({HEALTH} 2>/dev/null)" = healthy ]; then echo healthy; exit 0; fi
      if systemctl is-failed --quiet bharatvoice; then exit 1; fi
      sleep 5
    done
    exit 1"""
    if remote(instance, check, 810) != "healthy":
        raise SystemExit("App unhealthy")
    print("App healthy", flush=True)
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
    args = parser.parse_args()
    identity()
    instance = host()
    current = state(instance)
    print(instance, current, flush=True)
    if args.action == "teardown":
        teardown(instance, args.execute)
    elif args.execute:
        parser.error("--execute only applies to teardown")
    elif args.action == "up":
        up(instance, current)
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
