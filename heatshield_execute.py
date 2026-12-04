"""Run HeatShield's everyday tasks with one command, on Windows, macOS and Linux.

    python heatshield_execute.py              list the tasks
    python heatshield_execute.py setup        first run: databases, seed data, demo accounts
    python heatshield_execute.py run          start the API and the UI together (Ctrl+C stops both)
    python heatshield_execute.py lint test    run several tasks in order, stopping at the first failure

Only the standard library is used. Every tool runs as `python -m <tool>` with the Python that
started this script, so the active virtual environment is always the one used.
"""

from __future__ import annotations

import argparse
import os
import subprocess  # nosec B404 - runs fixed commands from this file, never user input
import sys
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = ROOT / "api"
UI = ROOT / "ui"
DEV = {"HEATSHIELD_ENV": "development"}
UI_APPS = "core,accounts,centres,dashboard,suggestions,heatshield_ui"
API_SERVER = ("-m", "flask", "--app", "heatshield_api", "run", "--port", "5000", "--debug")
UI_SERVER = ("manage.py", "runserver", "8000")

TASKS: dict[str, tuple[str, Callable[[], None]]] = {}


def task(name: str, help_text: str) -> Callable[[Callable[[], None]], Callable[[], None]]:
    """Register a function as the task `name`."""

    def register(func: Callable[[], None]) -> Callable[[], None]:
        TASKS[name] = (help_text, func)
        return func

    return register


def run(*args: str, cwd: Path = ROOT, env: dict[str, str] | None = None) -> None:
    """Run `python <args>` in `cwd`. Stop the whole script if it fails."""
    where = cwd.relative_to(ROOT).as_posix() if cwd != ROOT else "."
    print(f"\n$ python {' '.join(args)}   (in {where})", flush=True)
    command = [sys.executable, *args]
    result = subprocess.run(command, cwd=cwd, env={**os.environ, **(env or {})}, check=False)  # noqa: S603
    if result.returncode != 0:
        sys.exit(result.returncode)


def flask(*args: str) -> tuple[str, ...]:
    return ("-m", "flask", "--app", "heatshield_api", *args)


@task("setup", "First run: build both databases, then load the fictional data and demo accounts")
def setup() -> None:
    migrate()
    seed()


@task("migrate", "Apply database migrations for the API and the UI")
def migrate() -> None:
    run(*flask("db", "upgrade"), cwd=API, env=DEV)
    run("manage.py", "migrate", cwd=UI, env=DEV)


@task("seed", "Load the fictional cooling centres and demo accounts (safe to repeat)")
def seed() -> None:
    run(*flask("seed-centres"), cwd=API, env=DEV)
    run("manage.py", "seed_users", cwd=UI, env=DEV)


@task("run", "Start the API (:5000) and the UI (:8000) together; Ctrl+C stops both")
def run_both() -> None:
    env = {**os.environ, **DEV}
    servers = [
        subprocess.Popen([sys.executable, *API_SERVER], cwd=API, env=env),  # noqa: S603 - fixed command
        subprocess.Popen([sys.executable, *UI_SERVER], cwd=UI, env=env),  # noqa: S603 - fixed command
    ]
    print("\nAPI http://127.0.0.1:5000/health   UI http://127.0.0.1:8000   (Ctrl+C to stop)", flush=True)
    code = 0
    try:
        while all(server.poll() is None for server in servers):
            time.sleep(0.5)
        code = next(s.returncode for s in servers if s.poll() is not None) or 1
        print("\nOne server stopped, so the other is being stopped too.", flush=True)
    except KeyboardInterrupt:
        print("\nStopping both servers.", flush=True)
    finally:
        for server in servers:
            if server.poll() is None:
                server.terminate()
        for server in servers:
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
    if code:
        sys.exit(code)


@task("run-api", "Start only the Flask API on :5000")
def run_api() -> None:
    run(*API_SERVER, cwd=API, env=DEV)


@task("run-ui", "Start only the Django UI on :8000")
def run_ui() -> None:
    run(*UI_SERVER, cwd=UI, env=DEV)


@task("test", "Run all tests: API (pytest), then UI (Django)")
def test() -> None:
    run("-m", "pytest")
    run("manage.py", "test", cwd=UI)


@task("coverage", "Run all tests with one combined coverage report (fails under 80%)")
def coverage() -> None:
    env = {"COVERAGE_FILE": str(ROOT / ".coverage")}
    run("-m", "coverage", "erase", env=env)
    run("-m", "coverage", "run", "--source=api/heatshield_api", "-m", "pytest", env=env)
    ui_source = f"--source={UI_APPS}"
    ui_config = "--rcfile=../pyproject.toml"
    run("-m", "coverage", "run", "--append", ui_config, ui_source, "manage.py", "test", cwd=UI, env=env)
    run("-m", "coverage", "report", env=env)


@task("lint", "Check style and formatting with ruff")
def lint() -> None:
    run("-m", "ruff", "check", ".")
    run("-m", "ruff", "format", "--check", ".")


@task("format", "Fix what ruff can, then format the code")
def format_code() -> None:
    run("-m", "ruff", "check", "--fix", ".")
    run("-m", "ruff", "format", ".")


@task("typecheck", "Type-check the API with mypy")
def typecheck() -> None:
    run("-m", "mypy")


@task("audit", "Look for known vulnerabilities in the runtime dependencies")
def audit() -> None:
    run("-m", "pip_audit", "-r", "requirements.txt")


@task("check", "Everything CI runs: lint, typecheck, coverage and audit")
def check() -> None:
    lint()
    typecheck()
    coverage()
    audit()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python heatshield_execute.py",
        description="HeatShield tasks. Give one or more; they run in order.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="tasks:\n" + "\n".join(f"  {name:<10} {help_text}" for name, (help_text, _) in TASKS.items()),
    )
    parser.add_argument("tasks", nargs="*", metavar="task", help="one or more task names (listed below)")
    args = parser.parse_args(argv)
    unknown = [name for name in args.tasks if name not in TASKS]
    if unknown:
        parser.error(f"unknown task: {', '.join(unknown)}. Choose from: {', '.join(TASKS)}")
    if not args.tasks:
        parser.print_help()
    for name in args.tasks:
        TASKS[name][1]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
