"""The task runner must offer every command the docs mention, and fail clearly on bad input."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

import heatshield_execute as hx

ROOT = Path(__file__).resolve().parents[1]
DOCS = [ROOT / "README.md", ROOT / "docs" / "ADDING_A_SLICE.md", ROOT / ".github" / "pull_request_template.md"]
DOCS += [ROOT / ".github" / "workflows" / "ci.yml"]


def test_every_documented_command_exists():
    mentioned = {m for doc in DOCS for m in re.findall(r"heatshield_execute\.py ([a-z-]+)", doc.read_text())}
    assert mentioned, "the docs should show how to use the script"
    assert mentioned <= set(hx.TASKS), mentioned - set(hx.TASKS)


def test_core_tasks_are_registered():
    expected = {"setup", "migrate", "seed", "run", "run-api", "run-ui", "test", "coverage", "lint", "check"}
    assert expected <= set(hx.TASKS)


def test_no_arguments_lists_tasks():
    out = subprocess.run([sys.executable, "heatshield_execute.py"], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0
    assert "setup" in out.stdout
    assert "check" in out.stdout


def test_unknown_task_fails_without_running_anything(monkeypatch):
    called = []
    monkeypatch.setitem(hx.TASKS, "lint", ("", lambda: called.append("lint")))
    with pytest.raises(SystemExit) as exc:
        hx.main(["lint", "nope"])
    assert exc.value.code == 2
    assert called == []


def test_tasks_run_in_order_and_stop_at_first_failure(monkeypatch):
    calls = []

    def fake_run(cmd, cwd, env, check):
        calls.append(cmd[1:])
        return subprocess.CompletedProcess(cmd, 1 if "ruff" in cmd else 0)

    monkeypatch.setattr(hx.subprocess, "run", fake_run)
    with pytest.raises(SystemExit) as exc:
        hx.main(["typecheck", "lint", "test"])
    assert exc.value.code == 1
    assert calls == [["-m", "mypy"], ["-m", "ruff", "check", "."]]


def test_dev_settings_only_for_setup_and_servers(monkeypatch):
    seen = []
    monkeypatch.setattr(hx, "run", lambda *a, cwd=hx.ROOT, env=None: seen.append((a, env)))
    hx.main(["migrate", "test"])
    migrate_envs = [env for args, env in seen if "upgrade" in args or "migrate" in args]
    test_envs = [env for args, env in seen if "pytest" in args or "test" in args]
    assert all(env == hx.DEV for env in migrate_envs)
    assert all(env is None for env in test_envs)


def test_check_runs_everything_ci_needs_in_order(monkeypatch):
    calls = []
    monkeypatch.setattr(hx, "run", lambda *a, cwd=hx.ROOT, env=None: calls.append(a))
    hx.main(["check"])
    tools = [a[1] for a in calls if a[0] == "-m"]
    first = {tool: tools.index(tool) for tool in ("ruff", "mypy", "coverage", "pip_audit")}
    assert first["ruff"] < first["mypy"] < first["coverage"] < first["pip_audit"]


def test_ci_runs_check_on_the_oldest_supported_python():
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    assert "python heatshield_execute.py check" in ci
    assert '"3.10"' in ci
