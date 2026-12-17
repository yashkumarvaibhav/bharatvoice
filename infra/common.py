"""Laptop controls for the approved team account. Never enable CLI history or debug."""

import configparser
import json
import os
import subprocess
from pathlib import Path

ACCOUNT = "232680382413"
REGION = "ap-south-1"
STACK = "bharatvoice-demo"
EIP = "eipalloc-0f9ee20525b8d8268"
IP = "3.109.250.178"
SITE = "bharatvoice.yashkumarvaibhav.in"
TAGS = [
    "Key=Owner,Value=yashkumarvaibhav",
    "Key=Project,Value=GitBooster",
    "Key=App,Value=bharatvoice",
]
PARAMS = [
    "openai-api-key-demo",
    "hmac-key",
    "keypad-key",
    "demo-access-code",
    "deploy-key",
]
REPO = "yashkumarvaibhav/bharatvoice"
KEY_TITLE = STACK + "-06b"
CONFIG = Path.home() / ".config/aureka"


def aws(*args, interactive=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("AWS_")}
    env.update(
        AWS_PROFILE="aureka",
        AWS_REGION=REGION,
        AWS_PAGER="",
        AWS_MAX_ATTEMPTS="1",
        AWS_SHARED_CREDENTIALS_FILE="/dev/null",
        AWS_EC2_METADATA_DISABLED="true",
    )
    result = subprocess.run(
        ["aws", *args, "--output", "json"],
        env=env,
        check=False,
        capture_output=not interactive,
        text=True,
    )
    if result.returncode:
        # Argument parsing errors can contain file contents. Only surface service errors.
        if args[:2] == ("ssm", "put-parameter"):
            raise SystemExit("SecureString upload failed")
        error = (result.stderr or "").strip()
        if "An error occurred (" in error and " when calling the " in error:
            raise SystemExit(error)
        raise SystemExit(f"{args[0]} {args[1]} failed locally or session expired")
    if not interactive and result.stdout.strip():
        return json.loads(result.stdout)


def identity():
    config = configparser.RawConfigParser()
    config.read(Path.home() / ".aws/config")
    profile = config["profile aureka"]
    if (
        profile.get("sso_account_id") != ACCOUNT
        or profile.get("sso_role_name") != "TeamDeveloper"
        or profile.get("region") != REGION
        or not profile.get("sso_session")
        or profile.get("cli_history") == "enabled"
        or "credential_process" in profile
        or "aws_access_key_id" in profile
        or "role_arn" in profile
    ):
        raise SystemExit("Require aureka TeamDeveloper SSO in Mumbai, CLI history off")
    caller = aws("sts", "get-caller-identity")
    if caller["Account"] != ACCOUNT or not caller["Arn"].startswith(
        f"arn:aws:sts::{ACCOUNT}:assumed-role/AWSReservedSSO_TeamDeveloper_"
    ):
        raise SystemExit("Unexpected AWS identity")


def budget():
    info = aws(
        "budgets",
        "describe-budget",
        "--account-id",
        ACCOUNT,
        "--budget-name",
        "Team-Budget-100USD",
    )["Budget"]
    spend = info["CalculatedSpend"]["ActualSpend"]
    print("AWS budget actual (delayed)", spend["Amount"], spend["Unit"])
    return float(spend["Amount"])
