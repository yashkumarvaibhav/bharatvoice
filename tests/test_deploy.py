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
