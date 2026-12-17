"""Provision once. Deploy private key exists only in tmpfs during upload."""

import argparse
import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

from common import CONFIG, KEY_TITLE, PARAMS, REPO, TAGS, aws, identity


def put(path, name, overwrite=False):
    aws(
        "ssm",
        "put-parameter",
        "--name",
        "/bharatvoice/" + name,
        "--type",
        "SecureString",
        "--tier",
        "Standard",
        "--value",
        path.as_uri(),
        *(["--overwrite"] if overwrite else ["--tags", *TAGS]),
    )
    print("Uploaded", name)


def access(tmp, rotate):
    destination = CONFIG / "demo-access-code.env"
    if destination.exists() != rotate:
        raise SystemExit("Unexpected owner invitation file state")
    code = secrets.token_hex(24)
    path = tmp / "access"
    path.write_text(code)
    with tempfile.NamedTemporaryFile(mode="w", dir=CONFIG, delete=False) as owner:
        owner.write("DEMO_ACCESS_CODE=" + code + "\n")
    try:
        put(path, "demo-access-code", rotate)
    except BaseException:
        Path(owner.name).unlink()
        raise
    os.replace(owner.name, destination)


def providers(tmp):
    # Validate both owner files before the first upload. Preserve existing tags.
    paths = []
    for name, variable in (
        ("gnani-api-key", "GNANI_API_KEY"),
        ("meta-model-api-key", "META_MODEL_API_KEY"),
    ):
        source = CONFIG / (name + ".env")
        if source.stat().st_mode & 0o077:
            raise SystemExit("Require private owner file")
        key, _, value = (
            source.read_text().strip().removeprefix("export ").partition("=")
        )
        value = value.strip().strip("\"'")
        if key != variable or not value or any(c.isspace() for c in value):
            raise SystemExit("Unexpected provider key format")
        path = tmp / name
        path.write_text(value)
        paths.append(path)
    existing = {
        p["Name"]: p["Type"]
        for p in aws(
            "ssm",
            "describe-parameters",
            "--parameter-filters",
            "Key=Name,Option=BeginsWith,Values=/bharatvoice/",
        )["Parameters"]
    }
    for path in paths:
        parameter = "/bharatvoice/" + path.name
        if parameter in existing and existing[parameter] != "SecureString":
            raise SystemExit("Expected SecureString")
        put(path, path.name, parameter in existing)


def provision(tmp):
    if (CONFIG / "demo-access-code.env").exists() or any(
        p["Name"].startswith("/bharatvoice/")
        for p in aws("ssm", "describe-parameters")["Parameters"]
    ):
        raise SystemExit("Provisioning already started")
    source = CONFIG / "openai-api-key-demo.env"
    if source.stat().st_mode & 0o077:
        raise SystemExit("Require private owner file")
    name, _, value = source.read_text().strip().removeprefix("export ").partition("=")
    value = value.strip().strip("\"'")
    if (
        name != "OPENAI_API_KEY_DEMO"
        or not value.startswith("sk-")
        or any(c.isspace() for c in value)
    ):
        raise SystemExit("Unexpected demo key format")
    for name, secret in zip(
        PARAMS[:3], (value, secrets.token_hex(32), secrets.token_hex(32)), strict=True
    ):
        path = tmp / name
        path.write_text(secret)
        put(path, name)
    access(tmp, False)
    key = tmp / "deploy"
    subprocess.run(
        ["ssh-keygen", "-q", "-t", "ed25519", "-C", KEY_TITLE, "-N", "", "-f", key],
        check=True,
    )
    pub = key.with_suffix(".pub").read_text()
    response = subprocess.run(
        ["gh", "api", f"repos/{REPO}/keys", "--input", "-"],
        input=json.dumps({"title": KEY_TITLE, "key": pub, "read_only": True}),
        capture_output=True,
        text=True,
        check=True,
    )
    added = json.loads(response.stdout)
    if added["read_only"] is not True or added["key"].split()[:2] != pub.split()[:2]:
        raise SystemExit("Deploy key mismatch")
    print("Read-only GitHub deploy key id", added["id"])
    put(key, "deploy-key")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("provision", "rotate", "providers"))
    args = parser.parse_args()
    os.umask(0o077)
    identity()
    with tempfile.TemporaryDirectory(dir="/dev/shm") as directory:
        if args.action == "providers":
            providers(Path(directory))
        elif args.action == "rotate":
            access(Path(directory), True)
        else:
            provision(Path(directory))
