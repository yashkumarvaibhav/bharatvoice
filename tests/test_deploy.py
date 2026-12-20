"""No cloud access. Protect the operator's retained resources."""

import importlib
from pathlib import Path

import pytest


@pytest.fixture
def ops(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "infra"))
    return importlib.import_module("demo")


def test_default_teardown_is_read_only(ops, monkeypatch, capsys):
    calls = []

    def read(*args):
        calls.append(args)
        return {"Addresses": [{"PublicIp": ops.IP, "InstanceId": "i-demo"}]}

    monkeypatch.setattr(ops, "aws", read)
    ops.teardown("i-demo", False)
    assert calls == [("ec2", "describe-addresses", "--allocation-ids", ops.EIP)]
    plan = capsys.readouterr().out
    assert "DRY RUN" in plan and plan.count("/bharatvoice/") == 5
    with pytest.raises(SystemExit, match="association"):
        ops.teardown("i-other", False)


def test_unexpected_stack_tags_stop_operations(ops, monkeypatch):
    monkeypatch.setattr(ops, "aws", lambda *args: {"Stacks": [{"Tags": []}]})
    with pytest.raises(SystemExit, match="tags"):
        ops.host()


def test_budget_freeze_precedes_start(ops, monkeypatch):
    monkeypatch.setattr(ops, "budget", lambda: 80)
    monkeypatch.setattr(
        ops, "aws", lambda *args: pytest.fail("Unexpected cloud request")
    )
    with pytest.raises(SystemExit, match="freeze"):
        ops.up("i-demo", "stopped")


def test_speed_deployment_pins_branch_rebuilds_and_verifies_image(ops):
    import json
    import subprocess

    speed = importlib.import_module("speed")
    previous = json.loads(Path("bench/results-07/internet.json").read_text())
    assert previous["revision"] == speed.BASE
    assert sum(r[3] for r in previous["after"]) == speed.PREVIOUS
    assert speed.PREVIOUS + speed.HOLD == 500_000_000
    command = speed.deployment("a" * 40)
    subprocess.run(["bash", "-n"], input=command, text=True, check=True)
    assert "refs/heads/task/07b-speed-answers" in command
    assert "refs/heads/main" not in command
    assert (
        command.index("docker build")
        < command.index("systemctl restart")
        < command.index("sha256sum")
    )
    with pytest.raises(ValueError):
        speed.deployment("HEAD")


def test_retained_host_refreshes_before_opening(ops):
    import subprocess

    revision = "a" * 40
    for daily, total, index in [(0, 0, False), (3, 7, True)]:
        command = ops.deployment(revision, daily, total, index)
        boot = command.split("<<'BOOT'\n")[1].split("\nBOOT\n")[0]
        for script in (command, boot):
            subprocess.run(["bash", "-n"], input=script, text=True, check=True)
        assert f"revision={revision}" in boot
        assert f"echo '{daily} {total} {'yes' if index else 'no'}'" in command
        assert "DAILY_CENTS=0 TOTAL_CENTS=0" in boot
        assert "export SPEECH=gnani DAILY_CENTS TOTAL_CENTS" in boot
        assert "BV_ADMIN_KEY=$(get admin-key 2>/dev/null || true)" in boot
        assert boot.index("export BV_ADMIN_KEY") < boot.index("240 app")
        assert "set -x" not in boot and "--with-decryption" in boot
        for key in ("gnani-api-key", "meta-model-api-key", "openai-api-key-demo"):
            assert boot.index("docker build") < boot.index(f"$(get {key})")
        for file in (
            "scripts/index_kb.py",
            "data/kb/rate_table.json",
            "bench/eval-07c/public-manifest.json",
        ):
            assert file in boot
        assert (
            boot.index("scripts.index_kb --hosted")
            < boot.index("check_index")
            < boot.index("240 caddy")
        )
    with pytest.raises(ValueError):
        ops.deployment("HEAD")


@pytest.mark.parametrize(
    "daily,total,index",
    [(-1, 1, False), (3, 2, False), (1, 100001, False), (0, 0, True)],
)
def test_invalid_window_never_contacts_cloud(ops, monkeypatch, daily, total, index):
    monkeypatch.setattr(ops, "budget", lambda: pytest.fail("Unexpected cloud request"))
    with pytest.raises(ValueError):
        ops.up("i-demo", "stopped", daily, total, index)


def test_provider_upload_uses_private_files_only(ops, monkeypatch, tmp_path, capsys):
    provision = importlib.import_module("provision")
    monkeypatch.setattr(provision, "CONFIG", tmp_path)
    calls = []

    def mock(*args):
        calls.append(args)
        return {
            "Parameters": [
                {"Name": "/bharatvoice/meta-model-api-key", "Type": "SecureString"}
            ]
        }

    monkeypatch.setattr(provision, "aws", mock)
    for name in ("gnani-api-key", "meta-model-api-key"):
        path = tmp_path / (name + ".env")
        path.write_text(name.upper().replace("-", "_") + "=synthetic-only\n")
        path.chmod(0o600)
    provision.providers(tmp_path)
    assert "synthetic-only" not in repr(calls) + capsys.readouterr().out
    _, create, update = calls
    assert "--tags" in create and "--overwrite" in update
    for args in (create, update):
        assert args[:2] == ("ssm", "put-parameter")
        assert "SecureString" in args
        assert args[args.index("--value") + 1].startswith("file://")


def test_hosted_index_uses_demo_ledger(monkeypatch):
    import sys
    from contextlib import nullcontext

    from scripts import index_kb

    calls = []
    monkeypatch.setattr(sys, "argv", ["index_kb", "--hosted"])
    monkeypatch.setenv("OPENAI_API_KEY_DEMO", "synthetic-demo")
    monkeypatch.setenv("OPENAI_API_KEY", "unused")
    monkeypatch.setenv("DATABASE_URL", "mock")
    monkeypatch.setenv("DAILY_CENTS", "2")
    monkeypatch.setenv("TOTAL_CENTS", "7")
    monkeypatch.setattr(
        index_kb.budget, "configure_demo", lambda *args: calls.append(args)
    )
    monkeypatch.setattr(index_kb.psycopg, "connect", lambda *a, **kw: nullcontext())

    def build(db, client):
        assert client.headers["Authorization"] == "Bearer synthetic-demo"
        assert calls == [(Path("/state/demo.sqlite3"), 2, 7)]
        calls.append("indexed")
        return 0

    monkeypatch.setattr(index_kb, "build", build)
    index_kb.main()
    assert calls[-1] == "indexed"


@pytest.fixture
def fixed_clock(ops, monkeypatch):
    class Clock(ops.datetime):
        @classmethod
        def now(cls, tz):
            return cls(2027, 1, 1, tzinfo=tz)

    monkeypatch.setattr(ops, "datetime", Clock)


@pytest.mark.parametrize(
    "action,value,message",
    [
        ("status", "2027-01-02T00:00:00Z", "only apply to up"),
        ("up", "invalid", "ISO-8601 UTC"),
        ("up", "2027-02-30T00:00:00Z", "valid UTC"),
        ("up", "2027-01-02T00:00:00", "ISO-8601 UTC"),
        ("up", "2027-01-02T00:00:00+05:30", "ISO-8601 UTC"),
        ("up", "2026-12-31T23:59:59Z", "future"),
        ("up", "2027-01-01T00:00:00Z", "future"),
        ("up", "2027-03-02T00:00:00.000001Z", "60 days"),
    ],
)
def test_invalid_expiry_precedes_identity(
    ops, fixed_clock, monkeypatch, capsys, action, value, message
):
    monkeypatch.setattr("sys.argv", ["demo.py", action, "--expires-at", value])
    monkeypatch.setattr(
        ops, "identity", lambda: pytest.fail("Unexpected cloud request")
    )
    with pytest.raises(SystemExit) as error:
        ops.main()
    assert error.value.code == 2
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, "boot-plus-two"),
        ("2027-01-31T18:29:59Z", "2027-01-31T18:29:59Z"),
        ("2027-03-02T00:00:00+00:00", "2027-03-02T00:00:00Z"),
    ],
)
def test_running_window_expiry(
    ops, fixed_clock, monkeypatch, tmp_path, value, expected
):
    import subprocess

    argv = ["demo.py", "up", "--daily-cents", "3", "--total-cents", "7"]
    if value:
        argv.extend(["--expires-at", value])
    monkeypatch.setattr("sys.argv", argv)
    monkeypatch.setattr(ops, "identity", lambda: None)
    monkeypatch.setattr(ops, "host", lambda: "i-demo")
    monkeypatch.setattr(ops, "state", lambda instance: "running")
    calls = []
    monkeypatch.setattr(ops, "up", lambda *args: calls.append(args))
    ops.main()
    assert calls == [("i-demo", "running", 3, 7, False, value)]
    command = ops.deployment("a" * 40, *calls[0][2:])
    # Execute only the window writer, reader and expiry fallback in a local directory.
    writer = next(
        line for line in command.splitlines() if line.endswith(" >/run/bv-window")
    )
    reader = command[command.index("DAILY_CENTS=0") : command.index("HMAC_KEY=$(get")]
    fallback = command[
        command.index('if test -z "$DEMO_EXPIRES_AT"') : command.index(
            "export HMAC_KEY"
        )
    ]
    script = f"""
date() {{ test "$*" = "-u -d +2 hours +%FT%TZ" || exit 1; echo boot-plus-two; }}
{writer}
{reader}
{fallback}
echo "$DAILY_CENTS $TOTAL_CENTS $index $DEMO_EXPIRES_AT"
""".replace("/run/bv-window", "./window")
    assert (
        subprocess.check_output(
            ["bash", "-euc", script], cwd=tmp_path, text=True
        ).strip()
        == f"3 7 no {expected}"
    )
